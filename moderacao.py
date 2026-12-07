
import unicodedata
import re

PALAVRAS_PROIBIDAS = [
    "idiota",
    "burro",
    "retardado",
    "imbecil",
    "desgracado",
    "inutil",
    "estupido",
    "otario",
    "babaca",
    "palhaco",
    "lixo humano"
]

PALAVRAS_RISCO = [
    "quero me machucar",
    "penso em me machucar",
    "estou pensando em me machucar",
    "nao quero mais viver",
    "nao aguento mais viver",
    "quero acabar com tudo",
    "quero morrer",
    "penso em morrer",
    "quero desaparecer",
    "estou em perigo",
    "nao estou seguro",
    "nao estou segura",
    "posso me machucar",
    "preciso de ajuda urgente"
]


def normalizar(texto):
    texto = texto.lower()
    texto = unicodedata.normalize("NFD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    return texto


def contem_expressao(texto, expressao):
    padrao = r"(?<!\w)" + re.escape(expressao) + r"(?!\w)"
    return re.search(padrao, texto) is not None


def verificar_mensagem(mensagem):
    texto = normalizar(mensagem)

    # Primeiro verifica situações de risco
    for expressao in PALAVRAS_RISCO:
        if contem_expressao(texto, normalizar(expressao)):
            return {
                "permitida": True,
                "risco": True,
                "aviso": (
                    "Percebemos que você pode estar passando por "
                    "um momento difícil. Você não precisa enfrentar "
                    "isso sozinho. Procure um adulto de confiança "
                    "e apoio profissional. O CVV oferece atendimento "
                    "gratuito, 24 horas, pelo telefone 188 ou pelo "
                    "chat no site https://cvv.org.br."
                )
            }

    # Depois verifica ofensas
    for expressao in PALAVRAS_PROIBIDAS:
        if contem_expressao(texto, normalizar(expressao)):
            return {
                "permitida": False,
                "risco": False,
                "aviso": (
                    "Mensagem não enviada. A Rede Acolhe não permite "
                    "ofensas, xingamentos ou linguagem desrespeitosa. "
                    "Reformule sua mensagem com respeito."
                )
            }

    return {
        "permitida": True,
        "risco": False,
        "aviso": ""
    }
