"""Check and build the submission archives. Usage: python3 scripts/package-plugins.py [--output build/plugins]"""
import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
NAME='trialagents-lab'
FILES={
    'chatgpt':{'plugin.json','mcp.json','README.md','skills/lab/SKILL.md','assets/logo.png','assets/logo-dark.png','assets/composer-icon.png','assets/composer-icon-dark.png'},
    'claude':{'.claude-plugin/plugin.json','.mcp.json','README.md','skills/lab/SKILL.md','icon.png'}}
# Directory scanners read random byte runs in a picture as commands. Keep icons small and free of metadata.
SHELL=rb'(?i)curl|wget|iwr|irm|iex|powershell|bash|\|\s*(?:ba|z|da|k)?sh|\bsh\b|\$\(|https?:|/bin/|eval|exec|base64|chmod'


def png(content,name):
    assert content.startswith(b'\x89PNG\r\n\x1a\n'),name
    kinds,i=set(),8
    while i<len(content):
        size=int.from_bytes(content[i:i+4],'big')
        kinds.add(content[i+4:i+8])
        i+=12+size
    assert kinds<={b'IHDR',b'PLTE',b'tRNS',b'IDAT',b'IEND'},(name,'metadata',kinds)
    assert len(content)<16*1024 and not re.search(SHELL,content),(name,'scanner risk')


def package(host,output):
    base=ROOT/'plugins'/host
    payload={p.relative_to(base).as_posix():p.read_bytes() for p in base.rglob('*') if p.is_file() and not p.is_symlink()}
    assert set(payload)==FILES[host],set(payload)^FILES[host]
    for path,content in payload.items():
        if path.endswith('.png'):
            png(content,path)
            continue
        assert not re.search(rb'(?i)claude|anthropic' if host=='chatgpt' else rb'(?i)chatgpt|openai',content),(path,'other assistant')
        assert not re.search(rb'(?i)hazard|bearer [a-z0-9]|sk-[a-z0-9]{8}|lab_mcp_token|password',content),(path,'copy or secret')
    readme=payload['README.md'].decode()
    assert '## Data sources and removal' in readme and 'contact@trialagents.com' in readme
    skill=payload['skills/lab/SKILL.md'].decode()
    assert skill.startswith('---\nname: lab\ndescription: ')
    if host=='chatgpt':
        manifest=json.loads(payload['plugin.json'])
        extension=manifest['extensions']['com.openai']
        interface,review=extension['interface'],extension['review']
        for key in ('composerIcon','composerIconDark','logo','logoDark'):
            assert interface[key].removeprefix('./') in payload
        assert extension['onboardingSkill'].removeprefix('./') in payload
        assert len(review['test_cases']['positive'])==5 and len(review['test_cases']['negative'])==3
        assert len(interface['defaultPrompt'])<=3 and len(interface['shortDescription'])<=30
        assert review['commerce'] is False and 'apps' not in extension
        server=json.loads(payload['mcp.json'])['mcpServers'][NAME]
        auth=server['extensions']['com.openai']['auth']
        assert (server['type'],server['url'])==('streamable-http','https://mcp.trialagents.com/lab/chatgpt')
        assert (auth['authorizationUrl'],auth['tokenUrl'],auth['registrationUrl'])==tuple('https://intel.trialagents.com/oauth/'+x for x in ('lab/authorize','lab/token','register'))
    else:
        manifest=json.loads(payload['.claude-plugin/plugin.json'])
        assert manifest['icon']=='./icon.png'
        assert json.loads(payload['.mcp.json'])['mcpServers']=={NAME:{'type':'http','url':'https://mcp.trialagents.com/lab/claude'}}
        listing=json.loads((ROOT/'.claude-plugin/marketplace.json').read_text())['plugins'][0]
        assert (listing['name'],listing['version'],listing['source'])==(NAME,manifest['version'],'./plugins/claude')
    assert manifest['name']==NAME
    target=output/f"{NAME}-{'chatgpt-submission' if host=='chatgpt' else 'claude'}-{manifest['version']}.zip"
    with zipfile.ZipFile(target,'w') as archive:
        for path,content in sorted(payload.items()):
            entry=zipfile.ZipInfo(path,(2026,12,1,0,0,0))
            entry.external_attr=0o100644<<16
            archive.writestr(entry,content,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert {n:archive.read(n) for n in archive.namelist()}==payload
    print(target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/plugins')
    output=parser.parse_args().output
    output.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        package(name,output)
