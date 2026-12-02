import unicodedata
import re

PALAVRAS_PROIBIDAS = [
    "idiota",
    "burro",
    "retardado",
    "imbecil",
    "desgraçado",
    "inútil"
]

PALAVRAS_RISCO = [
    "quero me machucar",
    "não quero mais viver",
    "quero acabar com tudo",
    "estou em perigo",
    "quero desaparecer",
    "penso em me machucar"
]


def normalizar(texto):
    texto = texto.lower()

    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(
        caractere for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    return texto


def verificar_mensagem(mensagem):
    texto = normalizar(mensagem)

    for palavra in PALAVRAS_RISCO:
        if normalizar(palavra) in texto:
            return {
                "permitida": True,
                "risco": True,
                "aviso": (
                    "Percebemos que você pode estar passando "
                    "por um momento difícil. Você não precisa "
                    "enfrentar isso sozinho. Procure um adulto "
                    "de confiança ou ajuda especializada. "
                    "O CVV atende gratuitamente pelo telefone 188 "
                    "e pelo site cvv.org.br."
                )
            }

    for palavra in PALAVRAS_PROIBIDAS:
        if normalizar(palavra) in texto:
            return {
                "permitida": False,
                "risco": False,
                "aviso": "Mensagem bloqueada: linguagem ofensiva."
            }

    return {
        "permitida": True,
        "risco": False,
        "aviso": ""
    }