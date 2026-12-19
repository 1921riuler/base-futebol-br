"""Insere em cada site a seção 'Publicação' (carrossel de cartões + legenda) logo abaixo do cabeçalho.

Lê os PNGs de C:/Users/riule/posts/<slug>/ e a legenda de posts/LEGENDAS.md,
copia as imagens para <site>/publicacoes/ e reescreve o bloco entre
<!--publicacao--> e <!--/publicacao--> do index.html (idempotente).
"""
import os, re, shutil, sys
sys.stdout.reconfigure(encoding='utf-8')
R = r'C:\Users\riule'
POSTS = R + r'\posts'

CSS = """<style>
#publicacao{background:#0b1210;border-bottom:1px solid #26332e;padding:36px 16px;color:#eaf1ee;font-family:Inter,system-ui,sans-serif}
#publicacao .pb{max-width:1000px;margin:0 auto;display:flex;flex-wrap:wrap;gap:28px;align-items:flex-start}
#publicacao .post{flex:0 1 460px;width:100%;max-width:460px;background:#141d1a;border:1px solid #26332e;border-radius:14px;overflow:hidden}
#publicacao .ph{display:flex;align-items:center;gap:10px;padding:10px 14px}
#publicacao .av{width:32px;height:32px;border-radius:50%;background:#43c493;color:#0b1210;display:grid;place-items:center;font-weight:700;font-family:'Barlow Condensed',Inter,sans-serif}
#publicacao .ph b{font-size:.92rem}#publicacao .ph span{color:#9bada6;font-size:.8rem;margin-left:auto}
#publicacao .car{position:relative}
#publicacao .trk{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;-webkit-overflow-scrolling:touch}
#publicacao .trk::-webkit-scrollbar{display:none}
#publicacao .trk img{flex:0 0 100%;width:100%;aspect-ratio:4/5;object-fit:cover;scroll-snap-align:start;cursor:zoom-in;display:block}
#publicacao .nv{position:absolute;top:50%;transform:translateY(-50%);width:34px;height:34px;border-radius:50%;border:0;background:rgba(11,18,16,.75);color:#eaf1ee;font-size:1.2rem;cursor:pointer}
#publicacao .nv:hover{background:#43c493;color:#0b1210}#publicacao .nv[hidden]{display:none}
#publicacao .pv{left:8px}#publicacao .nx{right:8px}
#publicacao .ct{position:absolute;top:10px;right:10px;background:rgba(11,18,16,.75);border-radius:12px;padding:2px 9px;font-size:.78rem}
#publicacao .dots{display:flex;justify-content:center;gap:6px;padding:10px 0 4px}
#publicacao .dots i{width:7px;height:7px;border-radius:50%;background:#26332e}#publicacao .dots i.on{background:#43c493}
#publicacao .side{flex:1 1 280px;min-width:260px}
#publicacao h2{font-family:'Barlow Condensed',Inter,sans-serif;font-size:2rem;margin:0 0 10px}
#publicacao .leg{color:#eaf1ee;line-height:1.6;margin:0 0 12px}
#publicacao .tags{color:#43c493;font-size:.9rem;margin:0 0 14px}
#publicacao .dica{color:#9bada6;font-size:.85rem;margin:0}
#lbx{position:fixed;inset:0;background:rgba(0,0,0,.92);display:none;align-items:center;justify-content:center;z-index:99;cursor:zoom-out}
#lbx.on{display:flex}#lbx img{max-height:96vh;max-width:96vw}
</style>
"""
JS = """<script>
(function(){
 var root=document.getElementById('publicacao'),trk=root.querySelector('.trk'),im=trk.children,n=im.length;
 var pv=root.querySelector('.pv'),nx=root.querySelector('.nx'),ct=root.querySelector('.ct'),dots=root.querySelectorAll('.dots i');
 function at(){return Math.round(trk.scrollLeft/trk.clientWidth)}
 function upd(){var i=at();ct.textContent=(i+1)+'/'+n;dots.forEach(function(d,k){d.classList.toggle('on',k===i)});pv.hidden=i===0;nx.hidden=i===n-1}
 function go(i){trk.scrollTo({left:i*trk.clientWidth,behavior:'smooth'})}
 trk.addEventListener('scroll',function(){requestAnimationFrame(upd)});
 pv.onclick=function(){go(at()-1)};nx.onclick=function(){go(at()+1)};
 root.addEventListener('keydown',function(e){if(e.key==='ArrowLeft')go(Math.max(0,at()-1));if(e.key==='ArrowRight')go(Math.min(n-1,at()+1))});
 var lb=document.getElementById('lbx'),li=lb.querySelector('img');
 Array.prototype.forEach.call(im,function(x){x.onclick=function(){li.src=x.src;li.alt=x.alt;lb.classList.add('on')}});
 lb.onclick=function(){lb.classList.remove('on')};
 document.addEventListener('keydown',function(e){if(e.key==='Escape')lb.classList.remove('on')});
 upd();
})();
</script>
"""

def legendas():
    txt = open(POSTS + r'\LEGENDAS.md', encoding='utf-8').read()
    out = {}
    for sec in re.split(r'^## ', txt, flags=re.M)[1:]:
        slug, _, corpo = sec.partition('\n')
        out[slug.strip()] = corpo.strip()
    return out

def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def main():
    leg = legendas()
    n = 0
    for slug in sorted(os.listdir(POSTS)):
        src = f'{POSTS}\\{slug}'
        if not os.path.isdir(src):
            continue
        dst = f'{R}\\{slug}\\publicacoes'
        old = f'{R}\\{slug}\\compartilhar'
        if os.path.isdir(old):
            shutil.rmtree(old)
        os.makedirs(dst, exist_ok=True)
        pngs = sorted(f for f in os.listdir(src) if f.endswith('.png'))
        for f in os.listdir(dst):
            if f not in pngs:
                os.remove(f'{dst}\\{f}')
        for f in pngs:
            shutil.copy2(f'{src}\\{f}', f'{dst}\\{f}')
        corpo, _, tags = leg[slug].partition(' #')
        tags = ('#' + tags) if tags else ''
        imgs = ''.join(f'<img src="publicacoes/{f}" loading="{"eager" if i == 0 else "lazy"}" alt="Quadro {i+1} de {len(pngs)} da publicação">' for i, f in enumerate(pngs))
        dots = ''.join(f'<i class="{"on" if i == 0 else ""}"></i>' for i in range(len(pngs)))
        setas = '<button class="nv pv" aria-label="Quadro anterior" hidden>‹</button><button class="nv nx" aria-label="Próximo quadro">›</button>' if len(pngs) > 1 else ''
        block = (f'<!--publicacao-->\n{CSS}<section id="publicacao" aria-label="Publicação"><div class="pb">'
                 f'<div class="post"><div class="ph"><div class="av">R</div><b>@1921riuler</b><span>Publicação</span></div>'
                 f'<div class="car"><div class="trk" tabindex="0">{imgs}</div><div class="ct">1/{len(pngs)}</div>{setas}</div>'
                 f'<div class="dots">{dots}</div></div>'
                 f'<div class="side"><h2>A análise em uma publicação</h2><p class="leg">{esc(corpo)}</p><p class="tags">{esc(tags)}</p>'
                 f'<p class="dica">Deslize ou use as setas para ver os quadros. Toque na imagem para ampliar.</p></div>'
                 f'</div></section>\n<div id="lbx"><img alt=""></div>\n{JS}<!--/publicacao-->\n')
        p = f'{R}\\{slug}\\index.html'
        h = open(p, encoding='utf-8').read()
        h = re.sub(r'<!--(compartilhar|publicacao)-->.*?<!--/\1-->\n', '', h, flags=re.S)
        assert '</header>' in h, slug
        h = h.replace('</header>', '</header>\n' + block, 1)
        open(p, 'w', encoding='utf-8', newline='').write(h)
        n += 1
        print(slug, len(pngs))
    print(n, 'sites')

if __name__ == '__main__':
    main()
