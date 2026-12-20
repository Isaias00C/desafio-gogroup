"""A saída dos e-mails do agente. Simulada, a não ser num teste com SMTP, e só para o EMAIL_TESTE.

Os dados do desafio não têm o e-mail de ninguém, então nunca existe um destinatário real.
"""

import os
import re
import smtplib
import ssl
from email.message import EmailMessage

UM_ENDERECO = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+")
TEMPO_LIMITE = 30
PORTA_PADRAO = 587
PORTA_SSL = 465


class FalhaNoEnvio(Exception):
    """O SMTP está configurado, mas o e-mail de teste não saiu."""


def modo() -> str:
    """`teste` se houver SMTP e EMAIL_TESTE; senão `simulado`."""
    return "teste" if os.environ.get("SMTP_SERVIDOR") and os.environ.get("EMAIL_TESTE") else "simulado"


def enviar(destinatario: str, assunto: str, texto: str) -> str:
    """Devolve como o e-mail saiu. `destinatario` é o papel (cliente, transportadora ou cd), não um endereço."""
    if modo() == "simulado":
        return "simulado"
    para = os.environ["EMAIL_TESTE"].strip()
    if not UM_ENDERECO.fullmatch(para):
        raise FalhaNoEnvio("EMAIL_TESTE precisa ser um único endereço de e-mail.")
    usuario = os.environ.get("SMTP_USUARIO")
    try:
        mensagem = EmailMessage()
        mensagem["From"] = os.environ.get("SMTP_REMETENTE") or usuario or para
        mensagem["To"] = para
        mensagem["Subject"] = f"[TESTE, seria para {destinatario}] {' '.join(assunto.split())}"
        mensagem.set_content(texto)
        with _conectar() as smtp:
            if usuario:
                smtp.login(usuario, os.environ.get("SMTP_SENHA", ""))
            smtp.send_message(mensagem, to_addrs=[para])  # só este, mesmo que o texto cite outro
    except (OSError, ValueError, smtplib.SMTPException) as erro:
        # Só o tipo: a mensagem do servidor pode repetir o usuário.
        raise FalhaNoEnvio(f"O e-mail de teste não saiu ({type(erro).__name__}).") from None
    return "teste"


def _conectar() -> smtplib.SMTP:
    """Sempre com TLS."""
    servidor = os.environ["SMTP_SERVIDOR"]
    porta = int(os.environ.get("SMTP_PORTA") or PORTA_PADRAO)
    contexto = ssl.create_default_context()
    if porta == PORTA_SSL:
        return smtplib.SMTP_SSL(servidor, porta, timeout=TEMPO_LIMITE, context=contexto)
    smtp = smtplib.SMTP(servidor, porta, timeout=TEMPO_LIMITE)
    try:
        smtp.starttls(context=contexto)
    except (OSError, smtplib.SMTPException):
        smtp.close()
        raise
    return smtp
