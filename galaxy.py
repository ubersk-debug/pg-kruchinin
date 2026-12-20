"""Оформление портала. Вся графика строится локально, без внешних шрифтов и скриптов."""
from base64 import b64encode
from functools import lru_cache
from math import sin, cos, pi
from random import Random

import streamlit as st


def svg(body, box="0 0 32 32"):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>'
    return "data:image/svg+xml;base64," + b64encode(source.encode()).decode()


STAR = 'M0 -21 Q1 -2 16 0 Q1 2 0 21 Q-1 2 -16 0 Q-1 -2 0 -21Z'
BADGE = svg(f'''<g fill="none" stroke="#62efdf" stroke-width="2.2" stroke-linejoin="round">
<path d="M32 49Q20 41 6 42V19Q20 19 32 27Q44 19 58 19V42Q44 41 32 49Z" fill="#11324c"/>
<path d="M32 49V27M10 15Q22 15 32 23Q42 15 54 15" stroke="#ddfffd"/>
<path d="M7 29C-9 42 13 54 43 45Q68 38 59 26" stroke-width="1.7"/></g>
<path d="{STAR}" transform="translate(32 11) scale(.5)" fill="#a8fff3"/>
<circle cx="52" cy="42" r="3" fill="#fff"/>''',"0 0 64 54")


def central_book():
    """Веер страниц, корешок и лучи над раскрытой книгой."""
    fan = []
    for side in (-1, 1):
        fan.append(f'<g transform="scale({side} 1)">')
        fan.append('<path d="M0 72 Q58 43 142 47 L113 -32 Q43 -43 0 -7Z" fill="#0c405d" stroke="#3af6df" stroke-width="3"/>')
        for k in range(6):
            y = 42 - k*3
            x = 136 - k*3
            fan.append(f'<path d="M0 {68-k} Q49 {y-10} {x} {y} L{x-25} {-35-k*4} Q40 {-46-k*4} 0 -7Z" fill="url(#edge)" stroke="#a1fff7" stroke-width="1.1"/>')
        fan.append('''<path d="M0 62 Q49 12 119 23 L92 -59 Q34 -68 0 -8Z" fill="url(#pages)" stroke="#e1fffc" stroke-width="2"/>
<path d="M0 62Q43 1 105 13 L80 -66 Q31 -69 0 -8Z" fill="url(#paper)" stroke="#efffff" stroke-width="2"/>
<path d="M0 62 Q10 4 54 -38 Q21 -30 0 -8Z" fill="#fff" opacity=".36"/>''')
        for j in range(8):
            dy = j*5.7
            fan.append(f'<path d="M14 {-1+dy} Q42 {-52+dy} {72+dy*.32} {-50+dy}" fill="none" stroke="#1b86ac" stroke-width="1.4" opacity=".38"/>')
        fan.append('</g>')
    return svg('''<defs>
<linearGradient id="paper" x2="95%" y2="30%"><stop stop-color="#f6ffff"/><stop offset=".18" stop-color="#bcfaf9"/><stop offset=".56" stop-color="#5abdda"/><stop offset="1" stop-color="#d5fffa"/></linearGradient>
<linearGradient id="pages" x2="60%" y2="80%"><stop stop-color="#c1ffff"/><stop offset="1" stop-color="#1677b4"/></linearGradient>
<linearGradient id="edge" x2="0" y2="1"><stop stop-color="#0d91ad"/><stop offset="1" stop-color="#08365a"/></linearGradient>
<radialGradient id="shine"><stop stop-color="white"/><stop offset=".1" stop-color="#93fff9"/><stop offset="1" stop-color="#20e2da" stop-opacity="0"/></radialGradient>
<linearGradient id="ray" x2="0" y2="1"><stop stop-color="#66fff5" stop-opacity="0"/><stop offset="1" stop-color="#ddffff" stop-opacity=".85"/></linearGradient>
</defs>
<ellipse cy="-23" rx="136" ry="107" fill="url(#shine)" opacity=".55"/>
<path d="M-65 -127 L-4 5H4 L65 -127Z" fill="url(#ray)" opacity=".45"/>
<path d="M-12 -144L-2 7H2L12 -144" fill="url(#ray)"/>'''
    + ''.join(fan) + f'''
<path d="M0 62V-9" stroke="#fff" stroke-width="3"/>
<ellipse cy="-74" rx="57" ry="57" fill="url(#shine)"/>
<path d="{STAR}" transform="translate(0 -75) scale(1.7)" fill="#fff"/>
<path d="{STAR}" transform="translate(-40 -66) scale(.42)" fill="#fff"/>
<path d="{STAR}" transform="translate(31 -102) scale(.33)" fill="#fff"/>
<ellipse cy="-8" rx="25" ry="17" fill="url(#shine)"/>
<path d="M-13 68 Q0 80 13 68" fill="none" stroke="#ccfffd" stroke-width="4"/>''', "-155 -150 310 245")


def dust():
    rng = Random(107)
    dots = []
    for n in range(610):
        x, y = rng.randrange(1200), rng.randrange(810)
        color = rng.choice(("#b9fff8","#5aaae9","#99dffd","#fafcff"))
        r = rng.choice((.45,.65,.85,1.05,1.2))
        dots.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" opacity="{rng.randrange(16,65)/100}"/>')
    return svg("".join(dots),"0 0 1200 810")


def rings():
    rng = Random(20)
    lines = ['''<defs><linearGradient id="orbit"><stop stop-color="#4ef8e4"/><stop offset=".33" stop-color="#97f5ff" stop-opacity=".3"/><stop offset=".66" stop-color="#18b6ff" stop-opacity=".25"/><stop offset="1" stop-color="#84dbff"/></linearGradient>
<radialGradient id="halo"><stop stop-color="#10dccd" stop-opacity=".45"/><stop offset=".48" stop-color="#0779a9" stop-opacity=".23"/><stop offset="1" stop-color="#164594" stop-opacity="0"/></radialGradient></defs>
<ellipse rx="330" ry="158" fill="url(#halo)"/>''']
    for a,b in [(160,55),(180,65),(225,77),(266,92),(282,99),(315,111)]:
        lines.append(f'<ellipse rx="{a}" ry="{b}" stroke="url(#orbit)" stroke-width="1.2" opacity=".7" fill="none"/>')
    for n in range(1350):
        t = rng.uniform(0,2*pi)
        a = rng.gauss(rng.choice((189,275,275)),19)
        x,y = int(a*cos(t)),int(a*sin(t)*.35+rng.gauss(0,5))
        color=rng.choice(('#89f8f6','#38cbea','#8d9fff','#ffffff'))
        lines.append(f'<circle cx="{x}" cy="{y}" r="{rng.choice((.5,.8,1,1.4))}" fill="{color}" opacity=".{rng.randint(2,8)}"/>')
    for x,y,k in [(-317,-17,.5),(-258,47,.63),(292,43,.43),(135,-122,.5),(-130,-121,.42),(231,-42,.5),(71,120,.35),(-115,99,.38),(204,87,.3)]:
        lines.append(f'<path d="{STAR}" transform="translate({x} {y}) scale({k})" fill="#befffb"/>')
    return svg(''.join(lines),'-355 -180 710 360')


def satellite(n, cover, edge):
    symbol = [
        f'<path d="{STAR}" transform="translate(33 35) scale(.56)"/>',
        '<path d="M19 41 L30 25 L35 33 L40 27 L48 41Z"/>',
        '<path d="M38 23A12 12 0 1 0 45 42Q28 43 38 23Z"/>',
        '<path d="M33 22L44 34L33 46L22 34Z" fill="none" stroke="#fafff5" stroke-width="2"/><circle cx="33" cy="34" r="4"/>'
    ][n%4]
    return svg(f'''<defs><linearGradient id="c" x2=".95" y2=".6"><stop stop-color="{cover}"/><stop offset="1" stop-color="{edge}"/></linearGradient></defs>
<path d="M5 8L57 5L63 76L9 82Q3 82 3 76Z" fill="{edge}" stroke="{cover}" stroke-width="2"/>
<path d="M10 67L58 65L60 74L9 79Q4 77 10 67Z" fill="#c6e4e6"/>
<path d="M11 74L60 70" stroke="#578299"/>
<path d="M42 71L42 85L46 81L50 84L50 70" fill="#ffb452"/>
<path d="M3 76V10Q3 5 10 4L58 1V67L11 71Q4 71 3 76Z" fill="url(#c)" stroke="{cover}" stroke-width="1.7"/>
<path d="M11 5V70" stroke="#001941" stroke-width="3" opacity=".42"/>
<path d="M15 5V70" stroke="white" opacity=".4"/>
<path d="M18 13L52 11V59L18 62Z" fill="none" stroke="#e7fffb" opacity=".6"/>
<g fill="#eafffb">{symbol}</g><path d="M24 51L43 50" stroke="#f4fffb" stroke-width="1.7" opacity=".8"/>''','0 0 66 87')


# Координаты на наклонной орбите. Сзади книги проходят за центральным знаком.
def orbit(n, radius, phase, seconds, colors):
    frames = []
    for j in range(49):
        t = (phase+j*7.5)*pi/180
        x,y,z = radius*cos(t), radius*.35*sin(t), sin(t)
        x,y = x*.978+y*.208, y*.978-x*.208
        # Смещение задано в долях размера самой обложки, браузеру не нужно менять вёрстку на каждом кадре.
        dx, dy = x / (710*.064), y / (710*.064*87/66)
        frames.append(f'{j/48*100:.3f}%{{z-index:{3 if z>0 else 1};transform:translate3d({100*dx-50:.2f}%,{100*dy-50:.2f}%,0) scale({.91+.2*z:.3f}) rotate({-10+27*cos(t):.1f}deg) perspective(220px) rotateY({32*sin(t):.1f}deg)}}')
    css='@keyframes book'+str(n)+'{'+''.join(frames)+'}'
    tag=f'<img alt="" class="sat" style="animation:book{n} {seconds}s linear infinite" src="{satellite(n,*colors)}">'
    return css,tag


@lru_cache(maxsize=1)
def artwork():
    palette=[('#5df5dc','#008798'),('#9cb8ff','#3746a4'),('#69deff','#0666bb'),('#cdabff','#6547bc'),('#ffc878','#bd5f35'),('#46eacd','#007478'),('#8ebfff','#164caa')]
    items=[orbit(i,278 if i<5 else 185,t,60 if i<5 else 46,palette[i]) for i,t in enumerate((197,269,341,53,125,226,46))]
    css=''.join(pair[0] for pair in items)
    books=''.join(pair[1] for pair in items)
    return css,('<div class="sky" aria-hidden="true">'
        f'<img class="rings" alt="" src="{rings()}"><img class="core" alt="" src="{central_book()}">{books}</div>')


def wordmark():
    return f'<div class="brand orbit-brand"><img alt="" width="42" src="{BADGE}">Умная библиотека</div>'




FRAME = """
.stApp{background:radial-gradient(ellipse at 30% 5%,#0d2741,transparent 58%),#060f1e!important}
.stApp :is(h1,h2,h3,h4),.stApp [data-testid="stMetricValue"]{font-family:Arial,sans-serif;letter-spacing:-.025em}
.stApp [data-testid="stSidebar"]{background:linear-gradient(180deg,#0b1c31,#061220);border-color:#1a3b50}
.stApp [data-testid="stMetric"]{background:linear-gradient(115deg,#11273b,#0d1d32);border:1px solid #235065;border-top:2px solid #38adac}
.stApp .orbit-brand{display:flex;align-items:center;gap:12px;letter-spacing:-.5px;font:700 19px/1.14 Arial,sans-serif;color:#f2fbff;margin-bottom:24px}
.orbit-brand img{width:42px!important;filter:drop-shadow(0 0 9px #26ffee50)}
.stApp .mast{background:radial-gradient(ellipse at top right,#145062,transparent 70%),#10233a;border-color:#266176}
.stApp [data-testid="stSidebar"] [role=radiogroup] label:has(input:checked){box-shadow:inset 3px 0 #53decd;background:#12384b}
.stApp :is([data-testid=stBaseButton-primary],[data-testid=stBaseButton-primaryFormSubmit]){background:linear-gradient(110deg,#56eed7,#53cfef)!important;border:0!important;color:#041c2b!important}
.stApp :is([data-testid=stBaseButton-primary],[data-testid=stBaseButton-primaryFormSubmit]) p{color:#041c2b!important;font-weight:700}
.stApp button:focus-visible{outline:2px solid #9effee!important;outline-offset:3px}
.stApp [data-testid=stSidebarUserContent]{padding-top:0}
.stApp [data-testid=stSidebar] [data-testid=stCaptionContainer] p{color:#b4cbe0!important}
.stApp [data-testid=stMainBlockContainer]{padding-top:3.2rem}
.stApp [data-testid=stHeader]{background:linear-gradient(180deg,#061321 45%,transparent)}
.stApp [data-testid=stSidebarCollapsedControl] button{width:auto;min-width:94px;min-height:40px;padding:5px 12px;border:1px solid #2a5a72;background:#10304a;border-radius:12px}
.stApp [data-testid=stSidebarCollapsedControl] button:after{content:"Меню";color:#92f2e3;font-weight:600;margin-left:4px}
.stApp [data-testid=stMetricLabel] p{overflow-wrap:anywhere;white-space:normal;line-height:1.26}
@media(max-width:1100px){
.stApp:not(:has(.sky)) [data-testid=stMainBlockContainer]{padding:4rem clamp(14px,3vw,34px) 65px}
.stApp:not(:has(.sky)) [data-testid=stMain] h1{font-size:clamp(26px,4vw,36px);line-height:1.12;overflow-wrap:anywhere}
.stApp:not(:has(.sky)) [data-testid=stMain] :is(h2,h3){font-size:clamp(21px,3vw,26px);line-height:1.23;overflow-wrap:anywhere}
.stApp [data-testid=stSidebar] [role=radiogroup] label{min-height:44px}
.stApp [data-testid=stSidebar]{max-width:89vw}
.stApp [data-testid=stSidebar] [data-testid=stSidebarHeader]{padding:10px 12px;height:53px}
.stApp [data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding-top:0}
.stApp [data-testid=stSidebar] .orbit-brand{margin:0 0 8px}
.stApp :is([data-testid=stButton] button,[data-testid=stFormSubmitButton] button,[data-testid=stCheckbox] label){min-height:44px}
.stApp input,.stApp textarea{font-size:16px!important}
.stApp [data-testid=stMain] [data-testid=stText]{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%}
.stApp [data-testid=stMain] [data-testid=stDataFrame]{max-width:100%;overflow:auto}
}
@media(max-width:760px){
.stApp:not(:has(.sky)) [data-testid=stHorizontalBlock]:has(>[data-testid=stColumn] [data-testid=stMetric]){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.stApp:not(:has(.sky)) [data-testid=stHorizontalBlock]:has(>[data-testid=stColumn] [data-testid=stMetric])>[data-testid=stColumn]{width:100%!important;min-width:0!important}
.stApp:not(:has(.sky)) [data-testid=stHorizontalBlock]:has([data-testid=stMetric])>[data-testid=stColumn]:last-child:nth-child(odd){grid-column:1/-1}
.stApp [data-testid=stMetric]{padding:9px 10px;border-radius:12px}
.stApp [data-testid=stMetricLabel]{min-height:34px;align-items:flex-start}
.stApp [data-testid=stMetricLabel] p{font-size:14px}
.stApp [data-testid=stMetricValue]{font-size:23px}
.stApp .mast{padding:16px 18px}
.stApp .page{padding:20px;font-size:18px}
.stApp .jacket{min-height:185px;max-width:280px;margin:6px auto}
.stApp [data-testid=stTabs] [role=tablist]{overflow-x:auto;scrollbar-width:thin}
.stApp [data-testid=stMain] [data-testid=stAlert] p{font-size:15px}
.stApp [data-testid=stMain] [data-testid=stExpander] summary{min-height:46px}
}
"""

LOGIN = """
.stApp:has(.sky){background:radial-gradient(ellipse at 28% 42%,#0c2947 0%,transparent 49%),radial-gradient(ellipse at 85% 40%,#0a1e35 0%,transparent 52%),#040c19!important}
.stApp:has(.sky) :is([data-testid=stSidebar],[data-testid=stHeader],[data-testid=stSidebarCollapsedControl]){display:none!important}
.stApp:has(.sky) [data-testid=stMainBlockContainer]{padding:0 4vw 26px;max-width:1390px}
.stApp:has(.sky) [data-testid=stMain]{background-image:linear-gradient(180deg,#050e1dd9,transparent 28%,transparent 54%,#050e1dd9 91%),var(--skybg);background-size:100% 100%,1200px 810px}
.stApp [data-testid=stElementContainer]:has([data-testid=stMarkdownContainer]>style:only-child){display:none}
.stApp:has(.sky) [data-testid=stMainBlockContainer]>[data-testid=stVerticalBlock]{gap:0}
.sky-header,.sky-footer{display:flex;align-items:center;justify-content:space-between;gap:1.6rem;font-family:Arial,sans-serif}
.sky-header{border-bottom:1px solid #7abada35;padding:clamp(16px,3.8vh,38px) 0}
.sky-header .university{display:flex;align-items:center;gap:15px;font-weight:600;letter-spacing:-.03em;color:#e3f6ff;font-size:clamp(17px,1.42vw,22px)}
.sky-header img{width:44px!important;height:38px;filter:drop-shadow(0 0 12px #22ceb477)}
.sky-header .year,.sky-footer small{font-weight:600;color:#69ecdc;font-size:12px;letter-spacing:1.65px}
.sky-footer{border-top:1px solid #7abada35;padding:clamp(18px,3.5vh,36px) 0 8px;align-items:start}
.sky-footer>div{color:#cee1ef;line-height:1.45;font-size:clamp(14px,1.23vw,17px)}
.sky-footer small{display:block;margin-bottom:6px;font-size:11px}
.sky-footer>div:last-child{text-align:right}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky){align-items:center;justify-content:space-between;gap:4%;flex-wrap:nowrap!important;min-height:clamp(500px,calc(100svh - 235px),880px);padding:24px 0 36px}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky)>[data-testid=stColumn]:first-child{flex:1 1 57%;width:auto;min-width:0}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky)>[data-testid=stColumn]:last-child{flex:0 1 420px;min-width:340px;width:auto;margin-right:3%}
.sky-cover{text-align:center;width:100%;margin:auto;max-width:760px;position:relative}
.sky{position:relative;width:100%;aspect-ratio:710/415;isolation:isolate;pointer-events:none}
.sky img{position:absolute;height:auto;max-width:none!important;margin:0!important;display:block}
.sky .rings{width:100%;left:0;top:50%;transform:translateY(-50%) rotate(-12deg);opacity:.97}
.sky .core{width:37.5%;left:50%;top:45%;z-index:2;transform:translate(-50%,-50%);filter:drop-shadow(0 4px 14px #04d9ee55)}
.sky .sat{width:6.4%;left:50%;top:50%;aspect-ratio:66/87;will-change:transform;filter:drop-shadow(0 4px 7px #02061b) drop-shadow(0 0 6px #51c8ff55)}
.sky-cover .sky-title{font:700 clamp(38px,4.35vw,65px)/1.08 Arial,sans-serif;letter-spacing:-.049em;color:#f5fbff;margin:-2% 0 14px}
.sky-cover .sky-title em{color:#63ecd9;font-style:normal}
.sky-cover .sky-sub{font:400 clamp(15px,1.32vw,20px)/1.45 Arial,sans-serif;color:#b9d1e6;text-wrap:balance}
.sky-cover details{position:absolute;top:0;right:2%;z-index:4;border:none;background:none;width:32px}
.sky-cover details summary{display:grid;place-items:center;cursor:pointer;list-style:none;border-radius:50%;width:32px;height:32px;border:1px solid #6092ab60;background:#07172785}
.sky-cover details summary::-webkit-details-marker{display:none}
.sky-cover details summary:before{content:"";width:8px;height:11px;border-left:3px solid #aad7e6;border-right:3px solid #aad7e6}
.sky-cover details[open] summary:before{width:0;height:0;border-left:9px solid #aad7e6;border-right:none;border-top:6px solid transparent;border-bottom:6px solid transparent}
.sky-cover details summary:hover{border-color:turquoise}
.sky-cover:has(details[open]) .sat{animation-play-state:paused!important}
.stApp .st-key-entryBox{background:linear-gradient(132deg,#112841ed,#0a1729f7 67%);border-radius:24px;border:1px solid #32556e;border-top-color:#487987;box-shadow:0 25px 70px #0003,0 0 45px #0f7eaf0c;padding:clamp(22px,2.7vw,40px);font-family:Arial,sans-serif}
.st-key-entryBox [data-testid=stForm],.st-key-entryBox [data-testid=stVerticalBlockBorderWrapper]:has([data-testid=stForm]){background:none!important;border:none!important;padding:0!important}
.stApp .st-key-entryBox h3{font-size:clamp(24px,2.2vw,31px);padding:0;margin:0;letter-spacing:-.04em}
.st-key-entryBox [data-testid=stHeadingWithActionElements] a{display:none}
.st-key-entryBox [data-testid=stForm] [data-testid=stVerticalBlock]{gap:18px}
.st-key-entryBox [data-testid=stTextInput] label p{font-size:15px;font-weight:500;color:#d9e7f4!important}
.stApp .st-key-entryBox [data-baseweb=input]{background:#071526!important;border:1px solid #35536b!important;border-radius:11px;min-height:49px;align-items:center}
.stApp .st-key-entryBox [data-baseweb=input]:focus-within{border-color:#5ce9d5!important;box-shadow:0 0 0 3px #4bd7bb13}
.stApp .st-key-entryBox [data-baseweb=base-input],.stApp .st-key-entryBox input{background:transparent!important}
.st-key-entryBox input::placeholder{color:#829bb3!important;-webkit-text-fill-color:#829bb3!important;opacity:.92}
.st-key-entryBox [data-testid=stFormSubmitButton] button{width:100%;border-radius:11px;min-height:49px;margin-top:8px}
.st-key-entryBox [data-testid=stFormSubmitButton] button:hover{filter:brightness(1.09);box-shadow:0 0 28px #44e8e43d}
.st-key-entryBox [data-testid=stFormSubmitButton] p{font-size:17px}
.entry-intro{font:15px/1.45 Arial,sans-serif;color:#adc6db;padding:10px 0 16px}
.stApp .st-key-entryBox h3{line-height:1.24}
@media(min-width:861px) and (max-height:780px){
.sky-cover{max-width:580px}.sky-header{padding:16px 0}.sky-footer{padding:16px 0}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky){min-height:calc(100svh - 185px);padding:12px 0 22px}
}
@media(max-width:860px){
.stApp:has(.sky) [data-testid=stMainBlockContainer]{max-width:620px;padding:0 5vw 25px}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky){flex-direction:column;align-items:stretch;gap:25px;padding:8px 0 22px}
.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky)>[data-testid=stColumn]:is(:first-child,:last-child){width:100%!important;min-width:0!important;flex:auto!important;margin:0}
.sky-cover{max-width:470px}.sky-cover .sky-title{font-size:clamp(29px,8.3vw,40px);margin-bottom:8px}
.sky-header{padding:15px 0;gap:10px}.sky-header .university{font-size:15px;gap:8px;line-height:1.15}.sky-header img{width:34px!important}
.sky-header .year{font-size:10px;letter-spacing:.6px;text-align:right;max-width:92px;line-height:1.4;text-wrap:balance}
.sky-footer{flex-direction:column;gap:15px;padding-top:20px}.sky-footer>div:last-child{text-align:left}
.sky-cover details{top:6px;right:0}.sky-cover .sky-sub{font-size:14px}.st-key-entryBox [data-testid=stForm] [data-testid=stVerticalBlock]{gap:12px}
}
@media(max-width:860px){.stApp:has(.sky) [data-testid=stHorizontalBlock]:has(.sky){gap:26px;min-height:auto}.sky-header .university{max-width:175px}.sky-header .year{max-width:114px}}
@media(prefers-reduced-motion:reduce){.sky .sat{animation-play-state:paused!important}.sky-cover details{display:none}}
@media(max-width:365px){.sky-header .university{font-size:14px}.sky-header .year{font-size:9px}.stApp .st-key-entryBox{padding:18px}.sky-cover .sky-title{font-size:8.1vw}}
@media(max-width:500px) and (max-height:750px){.entry-intro,.sky-sub{display:none}.sky-cover{max-width:290px}.sky-header{padding:9px 0}.st-key-entryBox h3{margin-bottom:14px!important}}
@media(max-width:860px) and (orientation:landscape) and (max-height:520px){.sky-cover{max-width:320px}.sky-cover .sky-title{font-size:26px}}
"""


def theme():
    st.markdown('<style>'+FRAME+'</style>', unsafe_allow_html=True)


def welcome(db, sign_in):
    motion, scene = artwork()
    st.markdown(f'<style>.stApp{{--skybg:url("{background()}")}}{LOGIN}{motion}</style>', unsafe_allow_html=True)
    st.markdown(f'<div class="sky-header"><div class="university"><img alt="" src="{BADGE}">Университет Иннополис</div><div class="year">УЧЕБНЫЙ ПРОЕКТ · 2026</div></div>', unsafe_allow_html=True)
    left, right = st.columns([1.52, 1],gap="medium",vertical_alignment="center")
    with left:
        st.markdown('<div class="sky-cover">'+scene+
            '<details><summary aria-label="Остановить или запустить вращение книг" title="Пауза или продолжение"></summary></details>'
            '<div class="sky-title" role="heading" aria-level="1">Умная <em>библиотека</em></div>'
            '<div class="sky-sub">Книги, читательские билеты и персональные подборки</div></div>', unsafe_allow_html=True)
    with right:
        with st.container(key="entryBox"):
            sign_in(db)
    st.markdown('<div class="sky-footer"><div><small>КУРС</small>Инженер-архитектор в сфере искусственного интеллекта</div>'
                '<div><small>АВТОР ПРОЕКТА</small>Кручинин Станислав Владимирович</div></div>',unsafe_allow_html=True)


background = lru_cache(maxsize=1)(dust)

