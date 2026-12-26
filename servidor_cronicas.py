#!/usr/bin/env python3
# Servidor de contas/salas do Crônicas do Reino Bugado — roda NESTE PC (VM do Muse).
# Somente biblioteca padrão. Contas de teste; senha guardada com hash+salt.
# Limites honestos: VM administrada pode reiniciar em manutenção; sem IP
# público garantido. Ver NUVEM_PC_MUSE.md.
import hashlib, json, os, random, secrets, string, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(BASE, "dados.json")
LOG = os.path.join(BASE, "servidor.log")
PORTA = int(os.environ.get("PORT", os.environ.get("CRONICAS_PORTA", "8765")))
_lock = threading.Lock()

def log(msg):
    linha = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(linha, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(linha + "\n")

def ler():
    try:
        with open(DADOS, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"contas": {}, "salas": {}}

def gravar(d):
    tmp = DADOS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DADOS)

def hash_senha(salt, senha):
    return hashlib.sha256((salt + ":" + senha).encode()).hexdigest()

class Handler(BaseHTTPRequestHandler):
    def _json(self, codigo, obj):
        corpo = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _corpo(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        if self.path == "/saude":
            d = ler()
            self._json(200, {"ok": True, "servico": "cronicas-contas-salas",
                             "contas": len(d["contas"]), "salas": len(d["salas"]),
                             "hora": time.strftime("%Y-%m-%d %H:%M:%S")})
        elif self.path.startswith("/salas/"):
            codigo = self.path.split("/")[-1].upper()
            sala = ler()["salas"].get(codigo)
            if sala:
                self._json(200, {"ok": True, "sala": sala})
            else:
                self._json(404, {"ok": False, "erro": "sala nao encontrada"})
        else:
            self._json(404, {"ok": False, "erro": "rota nao encontrada"})

    def do_POST(self):
        corpo = self._corpo()
        with _lock:
            d = ler()
            if self.path == "/conta/criar":
                nome = str(corpo.get("nome", "")).strip()
                senha = str(corpo.get("senha", ""))
                if len(nome) < 3 or len(senha) < 4:
                    return self._json(400, {"ok": False, "erro": "nome 3+ letras, senha 4+"})
                if nome in d["contas"]:
                    return self._json(409, {"ok": False, "erro": "nome ja existe"})
                salt = secrets.token_hex(8)
                d["contas"][nome] = {"salt": salt, "senha": hash_senha(salt, senha),
                                     "avatar": corpo.get("avatar", "luna"),
                                     "criada": time.strftime("%Y-%m-%d")}
                gravar(d)
                log("conta criada: %s" % nome)
                return self._json(201, {"ok": True, "nome": nome})
            if self.path == "/conta/entrar":
                nome = str(corpo.get("nome", "")).strip()
                conta = d["contas"].get(nome)
                if not conta or conta["senha"] != hash_senha(conta["salt"], str(corpo.get("senha", ""))):
                    return self._json(401, {"ok": False, "erro": "nome ou senha nao conferem"})
                log("login: %s" % nome)
                return self._json(200, {"ok": True, "nome": nome, "avatar": conta.get("avatar", "luna")})
            if self.path == "/salas":
                letras = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
                codigo = "".join(random.choice(letras) for _ in range(6))
                d["salas"][codigo] = {"codigo": codigo, "anfitriao": corpo.get("nome", "Visitante"),
                                      "endereco_jogo": corpo.get("endereco_jogo", ""),
                                      "porta_jogo": 24565, "criada": time.strftime("%Y-%m-%d %H:%M:%S")}
                gravar(d)
                log("sala criada: %s por %s" % (codigo, d["salas"][codigo]["anfitriao"]))
                return self._json(201, {"ok": True, "sala": d["salas"][codigo]})
            return self._json(404, {"ok": False, "erro": "rota nao encontrada"})

    def log_message(self, fmt, *args):
        pass

if __name__ == "__main__":
    log("servidor cronicas ouvindo em 0.0.0.0:%d (dados em %s)" % (PORTA, DADOS))
    ThreadingHTTPServer(("0.0.0.0", PORTA), Handler).serve_forever()
