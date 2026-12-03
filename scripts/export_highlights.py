"""Generate a self-contained print view from the reviewed notes, without video."""
import html
import re


def build_highlights(root, data, notes):
    # The reviewed summary precedes the asynchronously loaded lecture details.
    body = notes.split('<div id="spoken-notes">', 1)[0]
    body = body.replace('下列链接可直接回到具体讲解。', '下列时间可用于在课堂页面查找具体讲解。')
    body = re.sub(r'<details\b[^>]*>[\s\S]*?</details>', '', body)
    body = re.sub(r'<button\b[^>]*data-time="([\d.]+)"[^>]*>([\s\S]*?)</button>',
                  lambda m: '<span class="stamp">' + m[2].replace('↗', '') + '</span>', body)
    title = html.escape(data['title'])
    date = html.escape(data.get('date', ''))
    source = html.escape(data['source'], quote=True)
    document = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>''' + title + ''' - 课堂重点</title><style>
*{box-sizing:border-box}body{margin:0;background:#edf0f5;color:#202735;font:14px/1.7 "Microsoft YaHei","SimSun",sans-serif}
.toolbar{position:sticky;top:0;padding:14px;background:#fff;border-bottom:1px solid #ddd;text-align:center}
button{padding:10px 20px;border:0;border-radius:6px;background:#2858a0;color:#fff;cursor:pointer;font:inherit}
.toolbar span{margin-left:12px;color:#586174}main{max-width:850px;margin:24px auto;padding:36px 44px;background:white}
header{border-bottom:2px solid #2858a0;margin-bottom:24px;padding-bottom:16px}h1{font-size:24px}h2{font-size:21px}h3{font-size:18px;margin-top:26px;break-after:avoid}
p{margin:8px 0}small{font-size:12px;color:#536074}.callout,.card{border:1px solid #d6dfea;border-left:3px solid #547aa7;padding:14px 18px;margin:14px 0;break-inside:avoid}
.formula,.equation{font:23px/1.8 "Cambria Math","Microsoft YaHei",serif;margin:12px 0;overflow-wrap:anywhere}.equation-indent{padding-left:1.5em}.formula-label{display:block}
.symbol-list{display:grid;grid-template-columns:130px 1fr;gap:6px 12px}.symbol-list dt{font-weight:bold}.symbol-list dd{margin:0}
.stamp{display:inline-block;color:#365d8c;font-size:11px;margin:3px 12px 3px 0}a{color:#2858a0;overflow-wrap:anywhere}footer{margin-top:24px;border-top:1px solid #ddd;padding-top:12px;font-size:11px;color:#536074}
@page{size:A4;margin:16mm 16mm 18mm}@media print{body{background:white;font-size:11pt}.toolbar{display:none}main{max-width:none;margin:0;padding:0}h1{font-size:19pt}.formula,.equation{font-size:18pt}.callout,.card{box-shadow:none}.stamp{font-size:9pt}}
</style></head><body><div class="toolbar"><button id="print-pdf" onclick="window.print()">打印 / 保存为 PDF</button><span>目标打印机选择“另存为 PDF”</span></div><main><header><h1>''' + title + ''' · 课堂重点</h1><p>''' + date + '''</p></header>''' + body + '''<footer>保留课堂时间供回放查找；PDF 中的时间为文字索引。<br>原始回放：<a href="''' + source + '''">打开思源学堂课程回放（需登录）</a></footer></main><script>
if(location.hash==='#print')window.addEventListener('load',async()=>{await document.fonts.ready;window.print()});
</script></body></html>'''
    (root / 'highlights.html').write_text(document, encoding='utf-8')
