"""Monta a edição diária do Jornal QA e envia para o Discord via webhook.

Usa os feeds gerados em docs/ (merge_feeds.py) e o arquivo curiosidades.json.
Precisa da variável de ambiente DISCORD_WEBHOOK_URL.
Com --dry-run, só mostra o JSON da mensagem.
"""
import json
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).parent
BRT = timezone(timedelta(hours=-3))

SECOES = [
    # (arquivo, titulo, quantidade, cor, janela em horas)
    ("qa.xml", "🔎 Radar QA", 3, 0x8B5CF6, 24),
    ("dev-ti.xml", "💻 DEV & TI Hoje", 2, 0x3B82F6, 24),
    ("comunidade.xml", "👥 Comunidade", 1, 0x10B981, 168),  # posta menos: olha a última semana
]


def ler_feed(nome):
    caminho = ROOT / "docs" / nome
    if not caminho.exists():
        return []
    itens = []
    for item in ET.parse(caminho).getroot().iter("item"):
        data = item.findtext("pubDate")
        try:
            quando = parsedate_to_datetime(data) if data else None
        except (TypeError, ValueError):
            quando = None
        if quando and quando.tzinfo is None:  # "-0000" vem sem fuso: é UTC
            quando = quando.replace(tzinfo=timezone.utc)
        itens.append({
            "titulo": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "fonte": (item.findtext("category") or "").strip(),
            "quando": quando,
        })
    return itens


def escolher(itens, quantidade, ja_usados, janela):
    """Pega os mais recentes dentro da janela, variando as fontes."""
    limite = datetime.now(timezone.utc) - timedelta(hours=janela)
    recentes = [i for i in itens if i["quando"] and i["quando"] >= limite and i["link"] not in ja_usados]
    recentes.sort(key=lambda i: i["quando"], reverse=True)

    escolhidos, fontes = [], set()
    for i in recentes:  # 1ª passada: uma por fonte
        if i["fonte"] not in fontes:
            escolhidos.append(i)
            fontes.add(i["fonte"])
        if len(escolhidos) == quantidade:
            break
    for i in recentes:  # completa se faltar
        if len(escolhidos) == quantidade:
            break
        if i not in escolhidos:
            escolhidos.append(i)
    return escolhidos


def linha(item):
    titulo = item["titulo"].replace("[", "(").replace("]", ")")
    if len(titulo) > 150:
        titulo = titulo[:147] + "..."
    return f"• [{titulo}]({item['link']}) — *{item['fonte']}*"


def curiosidade_do_dia(hoje):
    lista = json.loads((ROOT / "curiosidades.json").read_text(encoding="utf-8"))
    c = lista[hoje.toordinal() % len(lista)]  # roda a lista inteira antes de repetir
    return c


def montar_mensagem():
    hoje = datetime.now(BRT).date()
    embeds, usados = [], set()

    for arquivo, titulo, qtd, cor, janela in SECOES:
        itens = escolher(ler_feed(arquivo), qtd, usados, janela)
        usados.update(i["link"] for i in itens)
        descricao = "\n".join(linha(i) for i in itens) or "_Nada novo por aqui hoje._"
        embeds.append({"title": titulo, "description": descricao, "color": cor})

    c = curiosidade_do_dia(hoje)
    embeds.append({
        "title": f"💡 Curiosidade de QA do dia — {c['titulo']}",
        "description": c["texto"],
        "color": 0xF59E0B,
        "footer": {"text": c["tag"]},
    })

    return {
        "username": "Jornal QA",
        "content": f"📰 **Jornal QA — {hoje.strftime('%d/%m/%Y')}**",
        "embeds": embeds,
        "allowed_mentions": {"parse": []},
    }


def enviar(mensagem, webhook):
    corpo = json.dumps(mensagem).encode("utf-8")
    for tentativa in range(3):
        req = urllib.request.Request(
            webhook, data=corpo, method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "jornal-qa-rss/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(f"Enviado (HTTP {resp.status})")
                return
        except urllib.error.HTTPError as e:
            print(f"Falha HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
            if e.code != 429 and e.code < 500:
                raise
        time.sleep(5)
    sys.exit("Não foi possível enviar para o Discord")


def main():
    mensagem = montar_mensagem()
    if "--dry-run" in sys.argv:
        print(json.dumps(mensagem, ensure_ascii=False, indent=2))
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook:
        sys.exit("Defina o secret DISCORD_WEBHOOK_URL no repositório")
    enviar(mensagem, webhook)


if __name__ == "__main__":
    main()
