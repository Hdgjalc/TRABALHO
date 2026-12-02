import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for
from pymongo import MongoClient
from dotenv import load_dotenv


# ==============================================================================
# 1. INICIALIZAÇÃO E CONFIGURAÇÕES GERAIS
# ==============================================================================
load_dotenv()
app = Flask(__name__)

# Conexão com MongoDB (Banco NoSQL para o histórico)
mongo_client = MongoClient(os.getenv("MONGO_URI"))
mongo_db = mongo_client["suporte_tecnico"]
historico_col = mongo_db["historicos"]

# Caminho do banco SQLite (Banco SQL principal)
DB_SQL = "chamados.db"


# ==============================================================================
# 2. FUNÇÕES DE BANCO DE DADOS (SQLITE & MONGODB)
# ==============================================================================

def get_sql_conn():
    """Abre e retorna uma conexão com o banco SQLite ativando chaves estrangeiras."""
    conn = sqlite3.connect(DB_SQL)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_sql_db():
    """Cria as tabelas no SQLite e insere dados iniciais caso o banco esteja vazio."""
    conn = get_sql_conn()
    cursor = conn.cursor()

    # Tabela de Usuários / Solicitantes
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            departamento TEXT NOT NULL
        )
    """)

    # Tabela de Categorias de chamados
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL
        )
    """)

    # Tabela Principal de Chamados
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chamados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            categoria_id INTEGER NOT NULL,
            equipamento TEXT NOT NULL,
            descricao TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Aberto',
            data_abertura TEXT NOT NULL,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
            FOREIGN KEY (categoria_id) REFERENCES categorias(id)
        )
    """)

    # Popula usuários iniciais se a tabela estiver vazia
    if cursor.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO usuarios (nome, departamento) VALUES (?, ?)",
            [
                ("Ana Silva", "Financeiro"),
                ("Carlos Souza", "Recursos Humanos"),
                ("Mariana Costa", "Comercial"),
                ("João Pereira", "TI / Infraestrutura")
            ]
        )

    # Popula categorias iniciais se a tabela estiver vazia
    if cursor.execute("SELECT COUNT(*) FROM categorias").fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO categorias (nome) VALUES (?)",
            [
                ("Hardware",),
                ("Software",),
                ("Rede / Internet",),
                ("Acesso / Senhas",)
            ]
        )

    conn.commit()
    conn.close()


def registrar_historico(chamado_id, responsavel, acao, observacoes):
    """Salva uma nova linha do tempo (log) do chamado dentro do MongoDB."""
    documento = {
        "chamado_id": int(chamado_id),
        "data": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "responsavel": responsavel,
        "acao": acao,
        "observacoes": observacoes
    }
    historico_col.insert_one(documento)


# ==============================================================================
# 3. ROTAS DA APLICAÇÃO WEB (FLASK)
# ==============================================================================

@app.route("/", methods=["GET"])
def index():
    """TELA INICIAL: Lista todos os chamados e carrega usuários/categorias para o formulário."""
    conn = get_sql_conn()

    chamados = conn.execute("""
        SELECT c.id, c.equipamento, c.status, c.data_abertura,
               u.nome AS solicitante, cat.nome AS categoria
        FROM chamados c
        JOIN usuarios u ON c.usuario_id = u.id
        JOIN categorias cat ON c.categoria_id = cat.id
        ORDER BY c.id DESC
    """).fetchall()

    usuarios = conn.execute("SELECT * FROM usuarios").fetchall()
    categorias = conn.execute("SELECT * FROM categorias").fetchall()
    conn.close()

    return render_template(
        "index.html",
        chamados=chamados,
        usuarios=usuarios,
        categorias=categorias
    )


@app.route("/chamados", methods=["POST"])
def criar_chamado():
    """CRIA CHAMADO: Salva o novo chamado no SQLite e registra a abertura no MongoDB."""
    usuario_id = request.form["usuario_id"]
    categoria_id = request.form["categoria_id"]
    equipamento = request.form["equipamento"]
    descricao = request.form["descricao"]
    data_atual = datetime.now().strftime("%d/%m/%Y %H:%M")

    # 1. Salva no SQLite
    conn = get_sql_conn()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO chamados (usuario_id, categoria_id, equipamento, descricao, status, data_abertura)
        VALUES (?, ?, ?, ?, 'Aberto', ?)
    """, (usuario_id, categoria_id, equipamento, descricao, data_atual))

    chamado_id = cursor.lastrowid
    solicitante = cursor.execute(
        "SELECT nome FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()["nome"]
    
    conn.commit()
    conn.close()

    # 2. Registra no histórico do MongoDB
    registrar_historico(
        chamado_id=chamado_id,
        responsavel=solicitante,
        acao="Abertura de Chamado",
        observacoes=f"Solicitação aberta para o equipamento '{equipamento}'."
    )

    return redirect(url_for("index"))


@app.route("/chamado/<int:id>", methods=["GET"])
def detalhes_chamado(id):
    """DETALHES: Busca os dados do chamado no SQLite e todo o histórico no MongoDB."""
    conn = get_sql_conn()
    chamado = conn.execute("""
        SELECT c.*, u.nome AS solicitante, u.departamento, cat.nome AS categoria
        FROM chamados c
        JOIN usuarios u ON c.usuario_id = u.id
        JOIN categorias cat ON c.categoria_id = cat.id
        WHERE c.id = ?
    """, (id,)).fetchone()
    conn.close()

    historico = list(historico_col.find({"chamado_id": id}).sort("_id", 1))

    return render_template("detalhes.html", chamado=chamado, historico=historico)


@app.route("/chamado/<int:id>/status", methods=["POST"])
def alterar_status(id):
    """ATUALIZA STATUS: Muda o status no SQLite e grava essa mudança no MongoDB."""
    novo_status = request.form["status"]
    responsavel = request.form["responsavel"]
    observacoes = request.form["observacoes"]

    conn = get_sql_conn()
    conn.execute("UPDATE chamados SET status = ? WHERE id = ?", (novo_status, id))
    conn.commit()
    conn.close()

    registrar_historico(
        chamado_id=id,
        responsavel=responsavel,
        acao=f"Status alterado para '{novo_status}'",
        observacoes=observacoes or "Sem observações adicionais."
    )

    return redirect(url_for("detalhes_chamado", id=id))


@app.route("/chamado/<int:id>/comentario", methods=["POST"])
def adicionar_comentario(id):
    """COMENTÁRIO: Adiciona apenas um comentário técnico no histórico do MongoDB."""
    responsavel = request.form["responsavel"]
    observacoes = request.form["observacoes"]

    registrar_historico(
        chamado_id=id,
        responsavel=responsavel,
        acao="Comentário Técnico",
        observacoes=observacoes
    )

    return redirect(url_for("detalhes_chamado", id=id))


# ==============================================================================
# 4. EXECUÇÃO DO SERVIDOR
# ==============================================================================
if __name__ == "__main__":
    init_sql_db()
    app.run(debug=True)
