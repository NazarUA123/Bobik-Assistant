"""Vista previa del lienzo Nightly, sin micrófono ni acceso al panel de control."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

face = Path(__file__).resolve().parents[1]/'android/app/src/main/assets/cara_combinada.html'
demo = '''<script>
var pasos=['normal','escuchar','pensar','hablar','normal','mirar','dormido'];
var paso=0, inicio=Date.now();
function avanzar(){paso=(paso+1)%pasos.length;inicio=Date.now();setModo(pasos[paso]);}
document.onclick=function(){
 var d=document.documentElement;
 if(d.requestFullscreen)d.requestFullscreen();else if(d.webkitRequestFullscreen)d.webkitRequestFullscreen();
 avanzar();
};
setInterval(function(){
 var ms=Date.now()-inicio;
 if(ms>3500)avanzar();
 if(modo==='hablar'||modo==='escuchar')nivelVoz(Math.abs(Math.sin(ms*.013)*Math.cos(ms*.005)));
},65);
</script>'''

class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/bobik':
            self.send_error(404)
            return
        content=face.read_text('utf8').replace('</body>',demo+'</body>').encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.end_headers()
        self.wfile.write(content)

if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',8789),Preview).serve_forever()
