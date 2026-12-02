
from flask import Flask, render_template, request, jsonify
from database import (
    criar_tabelas,
    entrar,
    buscar_conversa,
    salvar_mensagem,
    listar_mensagens,
    encerrar_conversa
)
from moderacao import verificar_mensagem

app = Flask(__name__)

criar_tabelas()


def identificar_usuario():
    """Identifica o participante pela aba atual do navegador."""
    usuario_id = request.headers.get("X-Usuario-ID", "").strip()
    tipo = request.headers.get("X-Tipo", "").strip()

    if not usuario_id or tipo not in ["estudante", "ouvinte"]:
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
    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Identificação não encontrada."}), 401

    conversa_id = buscar_conversa(usuario_id)

    return jsonify({
        "conectado": conversa_id is not None,
        "conversa_id": conversa_id
    })


@app.route("/api/mensagens", methods=["GET", "POST"])
def api_mensagens():
    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Identificação não encontrada."}), 401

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

        salvar_mensagem(conversa_id, tipo, mensagem)

        return jsonify({
            "sucesso": True,
            "risco": moderacao["risco"],
            "aviso": moderacao["aviso"]
        })

    return jsonify({
        "mensagens": listar_mensagens(conversa_id)
    })


@app.route("/api/encerrar", methods=["POST"])
def api_encerrar():
    usuario_id, tipo = identificar_usuario()

    if not usuario_id:
        return jsonify({"erro": "Identificação não encontrada."}), 401

    conversa_id = buscar_conversa(usuario_id)

    if conversa_id:
        encerrar_conversa(conversa_id)

    return jsonify({
        "mensagem": "Conversa encerrada e histórico apagado."
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
