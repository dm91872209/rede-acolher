
from flask import Flask, render_template, request, jsonify

from database import (
    criar_tabelas,
    limpar_sessoes_expiradas,
    entrar,
    buscar_conversa,
    buscar_estado_conversa,
    buscar_tipo_usuario,
    buscar_aviso_risco,
    salvar_mensagem,
    listar_mensagens,
    encerrar_conversa,
    ja_avaliou,
    registrar_avaliacao
)

from moderacao import verificar_mensagem

app = Flask(__name__)

criar_tabelas()


def identificar_usuario():
    usuario_id = request.headers.get("X-Usuario-ID", "").strip()

    if not usuario_id:
        return None, None

    tipo = buscar_tipo_usuario(usuario_id)

    if tipo not in ["estudante", "ouvinte"]:
        return None, None

    return usuario_id, tipo


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/estudante")
def estudante():
    return render_template("estudante.html")


@app.route("/ouvinte")
def ouvinte():
    return render_template("ouvinte.html")


@app.route("/conversa")
def conversa():
    return render_template("conversa.html")


@app.route("/api/entrar", methods=["POST"])
def api_entrar():
    dados = request.get_json() or {}
    tipo = dados.get("tipo")

    if tipo not in ["estudante", "ouvinte"]:
        return jsonify({"erro": "Tipo inválido."}), 400

    usuario_id, conversa_id = entrar(tipo)

    return jsonify({
        "usuario_id": usuario_id,
        "tipo": tipo,
        "conversa_id": conversa_id,
        "mensagem": "Você entrou na fila."
    })


@app.route("/api/status")
def api_status():
    limpar_sessoes_expiradas()

    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({
            "erro": "Identificação não encontrada ou sessão encerrada."
        }), 401

    estado = buscar_estado_conversa(usuario_id)

    if estado and estado["status"] == "encerrada":
        return jsonify({
            "conectado": False,
            "encerrada": True,
            "conversa_id": estado["id"],
            "avaliou": ja_avaliou(estado["id"], tipo)
        })

    conversa_id = buscar_conversa(usuario_id)

    if not conversa_id:
        return jsonify({
            "conectado": False,
            "encerrada": False,
            "conversa_id": None,
            "aviso_risco": ""
        })

    return jsonify({
        "conectado": True,
        "encerrada": False,
        "conversa_id": conversa_id,
        "aviso_risco": buscar_aviso_risco(conversa_id)
    })


@app.route("/api/mensagens", methods=["GET", "POST"])
def api_mensagens():
    limpar_sessoes_expiradas()

    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Sessão não encontrada."}), 401

    conversa_id = buscar_conversa(usuario_id)

    if not conversa_id:
        return jsonify({"erro": "Nenhuma conversa ativa."}), 404

    if request.method == "POST":
        dados = request.get_json() or {}
        mensagem = dados.get("mensagem", "").strip()

        if not mensagem:
            return jsonify({"erro": "Digite uma mensagem."}), 400

        if len(mensagem) > 1000:
            return jsonify({"erro": "Mensagem muito longa."}), 400

        moderacao = verificar_mensagem(mensagem)

        if not moderacao["permitida"]:
            return jsonify({
                "erro": moderacao["aviso"]
            }), 400

        aviso = moderacao["aviso"] if moderacao["risco"] else ""

        salvar_mensagem(
            conversa_id,
            tipo,
            mensagem,
            aviso
        )

        return jsonify({
            "sucesso": True,
            "risco": moderacao["risco"],
            "aviso": aviso
        })

    return jsonify({
        "mensagens": listar_mensagens(conversa_id)
    })


@app.route("/api/encerrar", methods=["POST"])
def api_encerrar():
    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Sessão não encontrada."}), 401

    conversa_id = buscar_conversa(usuario_id)

    if conversa_id:
        encerrar_conversa(conversa_id)

    return jsonify({
        "sucesso": True,
        "mensagem": "Conversa encerrada. Avalie sua experiência.",
        "avaliacao": True
    })


@app.route("/api/avaliar", methods=["POST"])
def api_avaliar():
    limpar_sessoes_expiradas()

    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Sessão não encontrada."}), 401

    estado = buscar_estado_conversa(usuario_id)

    if not estado or estado["status"] != "encerrada":
        return jsonify({
            "erro": "Não existe uma avaliação disponível."
        }), 400

    dados = request.get_json() or {}
    nota = dados.get("nota")

    notas_permitidas = [
        "Muito boa",
        "Boa",
        "Regular",
        "Não foi boa"
    ]

    if nota not in notas_permitidas:
        return jsonify({"erro": "Avaliação inválida."}), 400

    if ja_avaliou(estado["id"], tipo):
        return jsonify({
            "erro": "Você já enviou sua avaliação."
        }), 409

    sucesso = registrar_avaliacao(
        estado["id"],
        tipo,
        nota
    )

    if not sucesso:
        return jsonify({
            "erro": "Não foi possível registrar a avaliação."
        }), 400

    return jsonify({
        "sucesso": True,
        "mensagem": "Obrigado por avaliar o Rede Acolhe!"
    })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
