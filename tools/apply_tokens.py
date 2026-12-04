#!/usr/bin/env python3
"""design-tokens.json 값을 앱(app/index.html, docs/index.html)에 반영한다.
사용: python3 tools/apply_tokens.py   (다른 복사본까지 반영하려면 경로를 인자로: python3 tools/apply_tokens.py ../projects/moacook)
"""
import json,os,re,sys
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tok=json.load(open(os.path.join(root,'design-tokens.json'),encoding='utf-8'))
css=':root{'+';'.join('--c-%s:%s'%(k,v) for k,v in tok['color'].items())
css+=';'+';'.join('--%s:%spx'%(k,v) for k,v in tok['radius'].items())+';--font:'+tok['font']['family']+';--font-display:'+tok['font'].get('display',tok['font']['family'])+'}'
block='/* TOKENS:START (design-tokens.json에서 자동 생성. 직접 고치지 말고 json을 고치세요) */\n'+css+'\n/* TOKENS:END */'
link='<link id="tok-font" rel="stylesheet" href="%s">'%tok['font']['googleFontsUrl'] if tok['font'].get('googleFontsUrl') else ''
bases=[root]+[os.path.abspath(a) for a in sys.argv[1:]]
for b in bases:
    for f in ('app/index.html','docs/index.html'):
        p=os.path.join(b,f)
        if not os.path.exists(p):continue
        s=open(p,encoding='utf-8').read()
        s,n=re.subn(r'/\* TOKENS:START.*?TOKENS:END \*/',lambda m:block,s,flags=re.S)
        if n!=1:print('마커 없음:',p);continue
        s=re.sub(r'<link id="tok-font"[^>]*>\n?','',s)
        if link:s=s.replace('<head>\n','<head>\n'+link+'\n',1)
        open(p,'w',encoding='utf-8').write(s);print('반영:',p)
