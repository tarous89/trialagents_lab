// One durable marker per request. No message bodies or buyer details on NOTIFY.
export async function setupQuoteEvents(t){
  if((await t.unsafe("SELECT to_regclass('lab.quote_revisions') AS installed"))[0].installed)return
  await t.unsafe(`CREATE TABLE lab.quote_revisions(
    request text PRIMARY KEY REFERENCES lab.requests(id) ON DELETE CASCADE,
    marker uuid NOT NULL, transaction_id bigint NOT NULL)`)
  await t.unsafe(`CREATE FUNCTION lab.quote_changed() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog AS $$
    DECLARE q text;
    BEGIN
      CASE TG_TABLE_NAME
        WHEN 'requests' THEN q := NEW.id;
        WHEN 'responses' THEN
          SELECT request INTO q FROM lab.targets WHERE id=coalesce(NEW.target,OLD.target);
        WHEN 'mail_events' THEN
          SELECT request INTO q FROM lab.targets WHERE receipt=coalesce(NEW.receipt,OLD.receipt) LIMIT 1;
        WHEN 'outbox' THEN
          IF coalesce(NEW.kind,OLD.kind) NOT IN ('vendor','followup') THEN RETURN NULL; END IF;
          q := coalesce(NEW.request,OLD.request);
        ELSE q := coalesce(NEW.request,OLD.request);
      END CASE;
      INSERT INTO lab.quote_revisions AS v(request,marker,transaction_id)
        SELECT id,gen_random_uuid(),txid_current() FROM lab.requests WHERE id=q
        ON CONFLICT(request) DO UPDATE SET marker=excluded.marker,transaction_id=excluded.transaction_id
        WHERE v.transaction_id<>excluded.transaction_id;
      IF FOUND THEN PERFORM pg_notify('lab_quote_changed',q); END IF;
      RETURN NULL;
    END $$`)
  for(const name of ['requests','targets','responses','outbox','dispatch_reviews','dispatch_batches','mail_events']){
    const events=name==='requests'?'INSERT OR UPDATE':'INSERT OR UPDATE OR DELETE'
    await t.unsafe(`CREATE CONSTRAINT TRIGGER quote_changed AFTER ${events} ON lab.${name}
      DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lab.quote_changed()`)
  }
}

export const visibleQuote=`NOT EXISTS (
  SELECT 1 FROM lab.buyer_workspace w WHERE w.buyer=r.buyer AND
    (w.snapshot->'reqs' @> jsonb_build_array(jsonb_build_object('approved',r.id,'archived',true))
    OR w.snapshot->'archivedHistory' @> jsonb_build_array(jsonb_build_object('id',r.id))))`
export const markerSQL="coalesce((SELECT marker::text FROM lab.quote_revisions WHERE request=r.id),'0')"

export async function quoteMarker(sql,user,id){
  const [row]=await sql.unsafe(`SELECT ${markerSQL} AS marker FROM lab.requests r
    WHERE r.buyer=$1 AND r.id=$2 AND ${visibleQuote}`,[user.id,id])
  return row?.marker
}

// postgres.js multiplexes LISTEN on one separate, session-bound connection.
// Re-read after LISTEN (also on reconnect) to close the snapshot/subscription gap.
export async function quoteStream(sql,user,id,signal){
  if(typeof id!=='string'||!/^[a-f0-9-]{36}$/i.test(id)||!await quoteMarker(sql,user,id))throw new RangeError()
  const encode=new TextEncoder()
  let stop
  const body=new ReadableStream({
    start(controller){
      let closed=false,subscription,busy=false,dirty=false,last
      const beat=setInterval(()=>send(': heartbeat'),20000)
      const expiry=setTimeout(()=>stop(),300000)
      stop=()=>{
        if(closed)return
        closed=true
        clearInterval(beat)
        clearTimeout(expiry)
        signal.removeEventListener('abort',stop)
        subscription?.unlisten().catch(()=>{})
        try{controller.close()}catch{}
      }
      function send(line){
        if(closed)return
        if(controller.desiredSize<=0)return stop()
        controller.enqueue(encode.encode(line+'\n\n'))
      }
      async function check(){
        if(closed)return
        dirty=true
        if(busy)return
        busy=true
        try{
          while(dirty&&!closed){
            dirty=false
            const marker=await quoteMarker(sql,user,id)
            if(!marker){send('data: unavailable');stop();return}
            if(marker!==last)send('data: '+marker)
            last=marker
          }
        }catch{stop()}finally{busy=false}
      }
      if(signal.aborted)return stop()
      signal.addEventListener('abort',stop,{once:true})
      sql.listen('lab_quote_changed',q=>{if(q===id)void check()},check,stop)
        .then(sub=>{subscription=sub;if(closed)return sub.unlisten()}).catch(stop)
    },
    cancel(){stop()}
  })
  return new Response(body,{headers:{'Content-Type':'text/event-stream; charset=utf-8',
    'Cache-Control':'private, no-store, no-transform','X-Accel-Buffering':'no','X-Content-Type-Options':'nosniff'}})
}
