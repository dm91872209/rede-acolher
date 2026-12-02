import sqlite3
import uuid

BANCO = "rede_acolhe.db"


def conectar():
    conexao = sqlite3.connect(BANCO)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def criar_tabelas():
    conexao = conectar()

    conexao.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id TEXT PRIMARY KEY,
            tipo TEXT NOT NULL,
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS conversas (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS participantes (
            conversa_id TEXT,
            usuario_id TEXT,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id) ON DELETE CASCADE,
            FOREIGN KEY (usuario_id)
                REFERENCES usuarios(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id TEXT,
            remetente TEXT,
            mensagem TEXT,
            data TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id) ON DELETE CASCADE
        );
    """)

    conexao.commit()
    conexao.close()


def entrar(tipo):
    conexao = conectar()

    usuario_id = str(uuid.uuid4())

    conexao.execute(
        "INSERT INTO usuarios (id, tipo, status) VALUES (?, ?, ?)",
        (usuario_id, tipo, "aguardando")
    )

    outro_tipo = "ouvinte" if tipo == "estudante" else "estudante"

    outro = conexao.execute(
        """
        SELECT id FROM usuarios
        WHERE tipo = ? AND status = 'aguardando'
        LIMIT 1
        """,
        (outro_tipo,)
    ).fetchone()

    conversa_id = None

    if outro:
        conversa_id = str(uuid.uuid4())

        conexao.execute(
            "INSERT INTO conversas (id, status) VALUES (?, ?)",
            (conversa_id, "ativa")
        )

        conexao.execute(
            """
            INSERT INTO participantes (conversa_id, usuario_id)
            VALUES (?, ?)
            """,
            (conversa_id, usuario_id)
        )

        conexao.execute(
            """
            INSERT INTO participantes (conversa_id, usuario_id)
            VALUES (?, ?)
            """,
            (conversa_id, outro["id"])
        )

        conexao.execute(
            "UPDATE usuarios SET status = ? WHERE id IN (?, ?)",
            ("conectado", usuario_id, outro["id"])
        )

    conexao.commit()
    conexao.close()

    return usuario_id, conversa_id


def buscar_conversa(usuario_id):
    conexao = conectar()

    resultado = conexao.execute(
        """
        SELECT conversas.id
        FROM conversas
        JOIN participantes
        ON conversas.id = participantes.conversa_id
        WHERE participantes.usuario_id = ?
        AND conversas.status = 'ativa'
        LIMIT 1
        """,
        (usuario_id,)
    ).fetchone()

    conexao.close()

    return resultado["id"] if resultado else None


def salvar_mensagem(conversa_id, remetente, mensagem):
    conexao = conectar()

    conexao.execute(
        """
        INSERT INTO mensagens (conversa_id, remetente, mensagem)
        VALUES (?, ?, ?)
        """,
        (conversa_id, remetente, mensagem)
    )

    conexao.commit()
    conexao.close()


def listar_mensagens(conversa_id):
    conexao = conectar()

    mensagens = conexao.execute(
        """
        SELECT remetente, mensagem, data
        FROM mensagens
        WHERE conversa_id = ?
        ORDER BY id
        """,
        (conversa_id,)
    ).fetchall()

    conexao.close()

    return [dict(mensagem) for mensagem in mensagens]


def encerrar_conversa(conversa_id):
    conexao = conectar()

    conexao.execute(
        "DELETE FROM conversas WHERE id = ?",
        (conversa_id,)
    )

    conexao.commit()
    conexao.close()