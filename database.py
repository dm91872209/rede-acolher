
import sqlite3
import uuid

BANCO = "rede_acolhe.db"


def conectar():
    conexao = sqlite3.connect(BANCO, timeout=15)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


def criar_tabelas():
    conexao = conectar()

    conexao.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id TEXT PRIMARY KEY,
            tipo TEXT NOT NULL,
            status TEXT NOT NULL,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS conversas (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
            atividade_em TEXT DEFAULT CURRENT_TIMESTAMP,
            aviso_risco TEXT DEFAULT ''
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

        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id TEXT NOT NULL,
            tipo_usuario TEXT NOT NULL,
            nota TEXT NOT NULL,
            data TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(conversa_id, tipo_usuario)
        );
    """)

    # Atualização de bancos antigos
    colunas_usuarios = [
        c["name"] for c in
        conexao.execute("PRAGMA table_info(usuarios)").fetchall()
    ]

    if "criado_em" not in colunas_usuarios:
        conexao.execute(
            "ALTER TABLE usuarios ADD COLUMN criado_em TEXT"
        )
        conexao.execute("""
            UPDATE usuarios
            SET criado_em = CURRENT_TIMESTAMP
            WHERE criado_em IS NULL
        """)

    colunas_conversas = [
        c["name"] for c in
        conexao.execute("PRAGMA table_info(conversas)").fetchall()
    ]

    if "criado_em" not in colunas_conversas:
        conexao.execute(
            "ALTER TABLE conversas ADD COLUMN criado_em TEXT"
        )

    if "atividade_em" not in colunas_conversas:
        conexao.execute(
            "ALTER TABLE conversas ADD COLUMN atividade_em TEXT"
        )

    if "aviso_risco" not in colunas_conversas:
        conexao.execute(
            "ALTER TABLE conversas ADD COLUMN aviso_risco TEXT DEFAULT ''"
        )

    conexao.commit()
    conexao.close()


def limpar_sessoes_expiradas():
    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        # Conversas ativas sem atividade há mais de 2 horas
        antigas = conexao.execute("""
            SELECT id FROM conversas
            WHERE status = 'ativa'
            AND atividade_em < datetime('now', '-2 hours')
        """).fetchall()

        for conversa in antigas:
            encerrar_conversa_no_banco(conexao, conversa["id"])

        # Avaliações abandonadas há mais de 30 minutos
        expiradas = conexao.execute("""
            SELECT id FROM conversas
            WHERE status = 'encerrada'
            AND atividade_em < datetime('now', '-30 minutes')
        """).fetchall()

        for conversa in expiradas:
            encerrar_conversa_no_banco(conexao, conversa["id"])

        # Pessoas que ficaram esperando mais de 30 minutos
        conexao.execute("""
            DELETE FROM usuarios
            WHERE status = 'aguardando'
            AND criado_em < datetime('now', '-30 minutes')
        """)

        conexao.commit()

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()


def encerrar_conversa_no_banco(conexao, conversa_id):
    participantes = conexao.execute("""
        SELECT usuario_id FROM participantes
        WHERE conversa_id = ?
    """, (conversa_id,)).fetchall()

    ids = [p["usuario_id"] for p in participantes]

    conexao.execute(
        "DELETE FROM conversas WHERE id = ?",
        (conversa_id,)
    )

    for usuario_id in ids:
        conexao.execute(
            "DELETE FROM usuarios WHERE id = ?",
            (usuario_id,)
        )


def entrar(tipo):
    limpar_sessoes_expiradas()

    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        usuario_id = str(uuid.uuid4())

        conexao.execute("""
            INSERT INTO usuarios (id, tipo, status)
            VALUES (?, ?, 'aguardando')
        """, (usuario_id, tipo))

        outro_tipo = (
            "ouvinte" if tipo == "estudante" else "estudante"
        )

        outro = conexao.execute("""
            SELECT id FROM usuarios
            WHERE tipo = ?
            AND status = 'aguardando'
            ORDER BY criado_em, rowid
            LIMIT 1
        """, (outro_tipo,)).fetchone()

        conversa_id = None

        if outro:
            conversa_id = str(uuid.uuid4())

            conexao.execute("""
                INSERT INTO conversas (id, status)
                VALUES (?, 'ativa')
            """, (conversa_id,))

            conexao.executemany("""
                INSERT INTO participantes (conversa_id, usuario_id)
                VALUES (?, ?)
            """, [
                (conversa_id, usuario_id),
                (conversa_id, outro["id"])
            ])

            conexao.execute("""
                UPDATE usuarios
                SET status = 'conectado'
                WHERE id IN (?, ?)
            """, (usuario_id, outro["id"]))

        conexao.commit()

        return usuario_id, conversa_id

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()


def buscar_tipo_usuario(usuario_id):
    conexao = conectar()

    resultado = conexao.execute("""
        SELECT tipo FROM usuarios WHERE id = ?
    """, (usuario_id,)).fetchone()

    conexao.close()

    return resultado["tipo"] if resultado else None


def buscar_conversa(usuario_id):
    conexao = conectar()

    resultado = conexao.execute("""
        SELECT c.id
        FROM conversas c
        JOIN participantes p ON c.id = p.conversa_id
        WHERE p.usuario_id = ?
        AND c.status = 'ativa'
        LIMIT 1
    """, (usuario_id,)).fetchone()

    conexao.close()

    return resultado["id"] if resultado else None


def buscar_estado_conversa(usuario_id):
    conexao = conectar()

    resultado = conexao.execute("""
        SELECT c.id, c.status
        FROM conversas c
        JOIN participantes p ON c.id = p.conversa_id
        WHERE p.usuario_id = ?
        LIMIT 1
    """, (usuario_id,)).fetchone()

    conexao.close()

    return dict(resultado) if resultado else None


def buscar_aviso_risco(conversa_id):
    conexao = conectar()

    resultado = conexao.execute("""
        SELECT aviso_risco FROM conversas
        WHERE id = ?
    """, (conversa_id,)).fetchone()

    conexao.close()

    return resultado["aviso_risco"] if resultado else ""


def salvar_mensagem(conversa_id, remetente, mensagem, aviso_risco=""):
    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        conexao.execute("""
            INSERT INTO mensagens (conversa_id, remetente, mensagem)
            SELECT ?, ?, ?
            WHERE EXISTS (
                SELECT 1 FROM conversas
                WHERE id = ? AND status = 'ativa'
            )
        """, (conversa_id, remetente, mensagem, conversa_id))

        conexao.execute("""
            UPDATE conversas
            SET atividade_em = CURRENT_TIMESTAMP,
                aviso_risco = CASE
                    WHEN ? != '' THEN ?
                    ELSE aviso_risco
                END
            WHERE id = ? AND status = 'ativa'
        """, (aviso_risco, aviso_risco, conversa_id))

        conexao.commit()

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()


def listar_mensagens(conversa_id):
    conexao = conectar()

    mensagens = conexao.execute("""
        SELECT remetente, mensagem, data
        FROM mensagens
        WHERE conversa_id = ?
        ORDER BY id
    """, (conversa_id,)).fetchall()

    conexao.close()

    return [dict(mensagem) for mensagem in mensagens]


def encerrar_conversa(conversa_id):
    """
    Encerra a conversa para os dois participantes,
    apaga as mensagens e mantém os participantes
    temporariamente para que possam avaliar.
    """
    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        conexao.execute("""
            UPDATE conversas
            SET status = 'encerrada',
                atividade_em = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'ativa'
        """, (conversa_id,))

        conexao.execute("""
            DELETE FROM mensagens
            WHERE conversa_id = ?
        """, (conversa_id,))

        conexao.execute("""
            UPDATE usuarios
            SET status = 'avaliando'
            WHERE id IN (
                SELECT usuario_id
                FROM participantes
                WHERE conversa_id = ?
            )
        """, (conversa_id,))

        conexao.commit()

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()


def ja_avaliou(conversa_id, tipo_usuario):
    conexao = conectar()

    resultado = conexao.execute("""
        SELECT id FROM avaliacoes
        WHERE conversa_id = ?
        AND tipo_usuario = ?
    """, (conversa_id, tipo_usuario)).fetchone()

    conexao.close()

    return resultado is not None


def registrar_avaliacao(conversa_id, tipo_usuario, nota):
    """
    Registra uma avaliação por participante.
    Quando os dois avaliam, remove os registros
    temporários da conversa e dos usuários.
    """
    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        conversa = conexao.execute("""
            SELECT id FROM conversas
            WHERE id = ? AND status = 'encerrada'
        """, (conversa_id,)).fetchone()

        if not conversa:
            conexao.rollback()
            return False

        participante = conexao.execute("""
            SELECT u.id
            FROM usuarios u
            JOIN participantes p ON p.usuario_id = u.id
            WHERE p.conversa_id = ?
            AND u.tipo = ?
            AND u.status = 'avaliando'
        """, (conversa_id, tipo_usuario)).fetchone()

        if not participante:
            conexao.rollback()
            return False

        conexao.execute("""
            INSERT INTO avaliacoes (
                conversa_id, tipo_usuario, nota
            )
            VALUES (?, ?, ?)
        """, (conversa_id, tipo_usuario, nota))

        total = conexao.execute("""
            SELECT COUNT(*) AS total
            FROM avaliacoes
            WHERE conversa_id = ?
        """, (conversa_id,)).fetchone()["total"]

        if total >= 2:
            ids = conexao.execute("""
                SELECT usuario_id
                FROM participantes
                WHERE conversa_id = ?
            """, (conversa_id,)).fetchall()

            conexao.execute("""
                DELETE FROM conversas WHERE id = ?
            """, (conversa_id,))

            for item in ids:
                conexao.execute("""
                    DELETE FROM usuarios WHERE id = ?
                """, (item["usuario_id"],))

        conexao.commit()
        return True

    except sqlite3.IntegrityError:
        conexao.rollback()
        return False

    except Exception:
        conexao.rollback()
        raise

    finally:
        conexao.close()
