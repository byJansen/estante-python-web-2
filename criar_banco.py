"""Cria as tabelas iniciais e popula o banco estante.db com dados de semente."""

import os
from datetime import date, timedelta
from werkzeug.security import generate_password_hash

from banco import conectar


LIVROS_SEMENTE = [
    ("Dom Casmurro", "Machado de Assis", 1899, 3),
    ("Memórias Póstumas de Brás Cubas", "Machado de Assis", 1881, 2),
    ("Grande Sertão: Veredas", "João Guimarães Rosa", 1956, 2),
    ("Vidas Secas", "Graciliano Ramos", 1938, 3),
    ("Capitães da Areia", "Jorge Amado", 1937, 2),
    ("A Hora da Estrela", "Clarice Lispector", 1977, 2),
    ("Quarto de Despejo", "Carolina Maria de Jesus", 1960, 2),
    ("Triste Fim de Policarpo Quaresma", "Lima Barreto", 1915, 1),
]

LEITORES_SEMENTE = [
    ("Ana Beatriz Silva", "ana.silva@estante.org", "(11) 99123-4567"),
    ("Carlos Eduardo Santos", "carlos.santos@estante.org", "(11) 98234-5678"),
    ("Mariana Costa Oliveira", "mariana.oliveira@estante.org", "(11) 97345-6789"),
]


def criar_tabelas(conn) -> None:
    """Cria as quatro tabelas principais caso ainda não existam."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS livros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            autor TEXT NOT NULL,
            ano INTEGER NOT NULL,
            exemplares INTEGER NOT NULL CHECK (exemplares > 0),
            disponiveis INTEGER NOT NULL CHECK (disponiveis >= 0 AND disponiveis <= exemplares)
        );

        CREATE TABLE IF NOT EXISTS leitores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            telefone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS emprestimos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            livro_id INTEGER NOT NULL,
            leitor_id INTEGER NOT NULL,
            data_emprestimo TEXT NOT NULL,
            data_prevista TEXT NOT NULL,
            data_devolucao TEXT,
            FOREIGN KEY (livro_id) REFERENCES livros (id),
            FOREIGN KEY (leitor_id) REFERENCES leitores (id)
        );

        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL
        );
        """
    )


def popular_semente(conn) -> None:
    """Insere os registros iniciais de forma idempotente (sem duplicar)."""
    for titulo, autor, ano, exemplares in LIVROS_SEMENTE:
        existente = conn.execute(
            "SELECT id FROM livros WHERE titulo = ? AND autor = ?",
            (titulo, autor),
        ).fetchone()
        if existente is None:
            conn.execute(
                """
                INSERT INTO livros (titulo, autor, ano, exemplares, disponiveis)
                VALUES (?, ?, ?, ?, ?)
                """,
                (titulo, autor, ano, exemplares, exemplares),
            )

    for nome, email, telefone in LEITORES_SEMENTE:
        existente = conn.execute(
            "SELECT id FROM leitores WHERE email = ?",
            (email,),
        ).fetchone()
        if existente is None:
            conn.execute(
                """
                INSERT INTO leitores (nome, email, telefone)
                VALUES (?, ?, ?)
                """,
                (nome, email, telefone),
            )

    admin = conn.execute(
        "SELECT id FROM usuarios WHERE nome = ?",
        ("admin",),
    ).fetchone()
    if admin is None:
        senha_admin = os.environ.get("ADMIN_SENHA") or "trocar123"
        conn.execute(
            "INSERT INTO usuarios (nome, senha_hash) VALUES (?, ?)",
            ("admin", generate_password_hash(senha_admin)),
        )

    total_emprestimos = conn.execute(
        "SELECT COUNT(*) FROM emprestimos"
    ).fetchone()[0]

    if total_emprestimos == 0:
        hoje = date.today()
        emprestimos_semente = [
            (
                "Dom Casmurro",
                "ana.silva@estante.org",
                (hoje - timedelta(days=2)).isoformat(),
                (hoje + timedelta(days=12)).isoformat(),
            ),
            (
                "Vidas Secas",
                "carlos.santos@estante.org",
                (hoje - timedelta(days=4)).isoformat(),
                (hoje + timedelta(days=10)).isoformat(),
            ),
            (
                "A Hora da Estrela",
                "mariana.oliveira@estante.org",
                (hoje - timedelta(days=19)).isoformat(),
                (hoje - timedelta(days=5)).isoformat(),
            ),
        ]

        for titulo_livro, email_leitor, data_emp, data_prev in emprestimos_semente:
            livro = conn.execute(
                "SELECT id FROM livros WHERE titulo = ?",
                (titulo_livro,),
            ).fetchone()
            leitor = conn.execute(
                "SELECT id FROM leitores WHERE email = ?",
                (email_leitor,),
            ).fetchone()
            if livro is not None and leitor is not None:
                conn.execute(
                    """
                    INSERT INTO emprestimos (
                        livro_id, leitor_id, data_emprestimo, data_prevista, data_devolucao
                    )
                    VALUES (?, ?, ?, ?, NULL)
                    """,
                    (livro["id"], leitor["id"], data_emp, data_prev),
                )
                conn.execute(
                    """
                    UPDATE livros
                    SET disponiveis = disponiveis - 1
                    WHERE id = ? AND disponiveis > 0
                    """,
                    (livro["id"],),
                )


def main() -> None:
    """Executa criação das tabelas e inserção da semente inicial."""
    conn = conectar()
    try:
        with conn:
            criar_tabelas(conn)
            popular_semente(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
