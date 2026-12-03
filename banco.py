"""Módulo de acesso ao banco de dados SQLite da Estante."""

from datetime import date, timedelta
from pathlib import Path
import sqlite3

CAMINHO_BANCO = Path(__file__).resolve().parent / "estante.db"
PRAZO_EMPRESTIMO_DIAS = 14
MAX_EMPRESTIMOS_ATIVOS = 3


def conectar() -> sqlite3.Connection:
    """Abre e retorna uma conexão configurada com o banco SQLite."""
    conn = sqlite3.connect(CAMINHO_BANCO)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def listar_livros(busca: str = "") -> list[sqlite3.Row]:
    """Lista livros do acervo, filtrando por título ou autor quando informado."""
    termo = (busca or "").strip()
    conn = conectar()
    try:
        if termo:
            padrao = f"%{termo}%"
            return conn.execute(
                """
                SELECT id, titulo, autor, ano, exemplares, disponiveis
                FROM livros
                WHERE titulo LIKE ? OR autor LIKE ?
                ORDER BY titulo COLLATE NOCASE
                """,
                (padrao, padrao),
            ).fetchall()

        return conn.execute(
            """
            SELECT id, titulo, autor, ano, exemplares, disponiveis
            FROM livros
            ORDER BY titulo COLLATE NOCASE
            """
        ).fetchall()
    finally:
        conn.close()


def buscar_livro_por_id(livro_id: int) -> sqlite3.Row | None:
    """Busca um livro específico pelo ID."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT id, titulo, autor, ano, exemplares, disponiveis
            FROM livros
            WHERE id = ?
            """,
            (livro_id,),
        ).fetchone()
    finally:
        conn.close()


def criar_livro(titulo: str, autor: str, ano: int, exemplares: int) -> int:
    """Insere um novo livro no acervo com disponíveis igual a exemplares."""
    conn = conectar()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO livros (titulo, autor, ano, exemplares, disponiveis)
                VALUES (?, ?, ?, ?, ?)
                """,
                (titulo, autor, ano, exemplares, exemplares),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def atualizar_livro(
    livro_id: int, titulo: str, autor: str, ano: int, exemplares: int
) -> tuple[bool, str]:
    """Atualiza um livro ajustando disponíveis pela diferença de exemplares."""
    conn = conectar()
    try:
        with conn:
            livro = conn.execute(
                """
                SELECT id, exemplares, disponiveis
                FROM livros
                WHERE id = ?
                """,
                (livro_id,),
            ).fetchone()
            if livro is None:
                return False, "Livro não encontrado."

            ativos = conn.execute(
                """
                SELECT COUNT(*)
                FROM emprestimos
                WHERE livro_id = ? AND data_devolucao IS NULL
                """,
                (livro_id,),
            ).fetchone()[0]

            emprestados = max(livro["exemplares"] - livro["disponiveis"], ativos)
            if exemplares < emprestados:
                return (
                    False,
                    f"Não é possível reduzir para {exemplares} exemplar(es): "
                    f"há {emprestados} emprestado(s) no momento.",
                )

            diferenca = exemplares - livro["exemplares"]
            novos_disponiveis = livro["disponiveis"] + diferenca

            conn.execute(
                """
                UPDATE livros
                SET titulo = ?, autor = ?, ano = ?, exemplares = ?, disponiveis = ?
                WHERE id = ?
                """,
                (titulo, autor, ano, exemplares, novos_disponiveis, livro_id),
            )
            return True, ""
    finally:
        conn.close()


def contar_emprestimos_livro(livro_id: int) -> int:
    """Conta todos os empréstimos (ativos ou devolvidos) ligados a um livro."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT COUNT(*)
            FROM emprestimos
            WHERE livro_id = ?
            """,
            (livro_id,),
        ).fetchone()[0]
    finally:
        conn.close()


def excluir_livro(livro_id: int) -> tuple[bool, str]:
    """Exclui um livro apenas se não houver nenhum empréstimo apontando para ele."""
    conn = conectar()
    try:
        with conn:
            livro = conn.execute(
                """
                SELECT id
                FROM livros
                WHERE id = ?
                """,
                (livro_id,),
            ).fetchone()
            if livro is None:
                return False, "Livro não encontrado."

            total_emprestimos = conn.execute(
                """
                SELECT COUNT(*)
                FROM emprestimos
                WHERE livro_id = ?
                """,
                (livro_id,),
            ).fetchone()[0]

            if total_emprestimos > 0:
                return (
                    False,
                    "Este livro não pode ser excluído porque possui empréstimos "
                    "no histórico (ativos ou devolvidos).",
                )

            conn.execute(
                """
                DELETE FROM livros
                WHERE id = ?
                """,
                (livro_id,),
            )
            return True, ""
    finally:
        conn.close()


def listar_leitores(busca: str = "") -> list[sqlite3.Row]:
    """Lista leitores cadastrados, filtrando por nome quando informado."""
    termo = (busca or "").strip()
    conn = conectar()
    try:
        if termo:
            padrao = f"%{termo}%"
            return conn.execute(
                """
                SELECT id, nome, email, telefone
                FROM leitores
                WHERE nome LIKE ?
                ORDER BY nome COLLATE NOCASE
                """,
                (padrao,),
            ).fetchall()

        return conn.execute(
            """
            SELECT id, nome, email, telefone
            FROM leitores
            ORDER BY nome COLLATE NOCASE
            """
        ).fetchall()
    finally:
        conn.close()


def buscar_usuario_por_nome(nome: str) -> sqlite3.Row | None:
    """Busca um usuário pelo nome (para autenticação)."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT id, nome, senha_hash
            FROM usuarios
            WHERE nome = ?
            """,
            (nome,),
        ).fetchone()
    finally:
        conn.close()


def buscar_leitor_por_id(leitor_id: int) -> sqlite3.Row | None:
    """Busca um leitor específico pelo ID."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT id, nome, email, telefone
            FROM leitores
            WHERE id = ?
            """,
            (leitor_id,),
        ).fetchone()
    finally:
        conn.close()


def criar_leitor(
    nome: str, email: str, telefone: str
) -> tuple[bool, int | None, str]:
    """Cadastra um novo leitor garantindo unicidade amigável do e-mail."""
    conn = conectar()
    try:
        with conn:
            existente = conn.execute(
                """
                SELECT id
                FROM leitores
                WHERE LOWER(email) = LOWER(?)
                """,
                (email,),
            ).fetchone()
            if existente is not None:
                return False, None, "Já existe um leitor cadastrado com este e-mail."

            try:
                cursor = conn.execute(
                    """
                    INSERT INTO leitores (nome, email, telefone)
                    VALUES (?, ?, ?)
                    """,
                    (nome, email, telefone),
                )
                return True, cursor.lastrowid, ""
            except sqlite3.IntegrityError:
                return False, None, "Já existe um leitor cadastrado com este e-mail."
    finally:
        conn.close()


def atualizar_leitor(
    leitor_id: int, nome: str, email: str, telefone: str
) -> tuple[bool, str]:
    """Atualiza um leitor verificando se o e-mail pertence a outro cadastro."""
    conn = conectar()
    try:
        with conn:
            leitor = conn.execute(
                """
                SELECT id
                FROM leitores
                WHERE id = ?
                """,
                (leitor_id,),
            ).fetchone()
            if leitor is None:
                return False, "Leitor não encontrado."

            conflito = conn.execute(
                """
                SELECT id
                FROM leitores
                WHERE LOWER(email) = LOWER(?) AND id != ?
                """,
                (email, leitor_id),
            ).fetchone()
            if conflito is not None:
                return False, "Já existe outro leitor cadastrado com este e-mail."

            try:
                conn.execute(
                    """
                    UPDATE leitores
                    SET nome = ?, email = ?, telefone = ?
                    WHERE id = ?
                    """,
                    (nome, email, telefone, leitor_id),
                )
                return True, ""
            except sqlite3.IntegrityError:
                return False, "Já existe outro leitor cadastrado com este e-mail."
    finally:
        conn.close()


def contar_emprestimos_leitor(leitor_id: int) -> int:
    """Conta todos os empréstimos (ativos ou devolvidos) ligados a um leitor."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT COUNT(*)
            FROM emprestimos
            WHERE leitor_id = ?
            """,
            (leitor_id,),
        ).fetchone()[0]
    finally:
        conn.close()


def excluir_leitor(leitor_id: int) -> tuple[bool, str]:
    """Exclui um leitor apenas se não houver nenhum empréstimo apontando para ele."""
    conn = conectar()
    try:
        with conn:
            leitor = conn.execute(
                """
                SELECT id
                FROM leitores
                WHERE id = ?
                """,
                (leitor_id,),
            ).fetchone()
            if leitor is None:
                return False, "Leitor não encontrado."

            total_emprestimos = conn.execute(
                """
                SELECT COUNT(*)
                FROM emprestimos
                WHERE leitor_id = ?
                """,
                (leitor_id,),
            ).fetchone()[0]

            if total_emprestimos > 0:
                return (
                    False,
                    "Este leitor não pode ser excluído porque possui empréstimos "
                    "no histórico (ativos ou devolvidos).",
                )

            conn.execute(
                """
                DELETE FROM leitores
                WHERE id = ?
                """,
                (leitor_id,),
            )
            return True, ""
    finally:
        conn.close()


def listar_emprestimos(status: str = "todos") -> list[sqlite3.Row]:
    """Lista empréstimos unindo livros e leitores e calculando o status com date.today()."""
    hoje = date.today().isoformat()
    filtro = (status or "todos").strip().lower()

    condicoes = {
        "ativos": "e.data_devolucao IS NULL",
        "atrasados": "e.data_devolucao IS NULL AND e.data_prevista < ?",
        "devolvidos": "e.data_devolucao IS NOT NULL",
    }

    where_sql = ""
    params: list[str] = [hoje]
    if filtro in condicoes:
        where_sql = f"WHERE {condicoes[filtro]}"
        if filtro == "atrasados":
            params.append(hoje)

    conn = conectar()
    try:
        return conn.execute(
            f"""
            SELECT
                e.id,
                e.livro_id,
                e.leitor_id,
                l.titulo AS livro_titulo,
                le.nome AS leitor_nome,
                e.data_emprestimo,
                e.data_prevista,
                e.data_devolucao,
                CASE
                    WHEN e.data_devolucao IS NOT NULL THEN 'Devolvido'
                    WHEN e.data_prevista < ? THEN 'Atrasado'
                    ELSE 'No prazo'
                END AS status
            FROM emprestimos e
            JOIN livros l ON l.id = e.livro_id
            JOIN leitores le ON le.id = e.leitor_id
            {where_sql}
            ORDER BY
                CASE WHEN e.data_devolucao IS NULL THEN 0 ELSE 1 END,
                e.data_prevista ASC,
                e.id DESC
            """,
            params,
        ).fetchall()
    finally:
        conn.close()


def obter_resumo_painel() -> dict:
    """Retorna contagens para o painel: títulos, exemplares disponíveis, ativos e atrasados."""
    hoje = date.today().isoformat()
    conn = conectar()
    try:
        titulos = conn.execute("SELECT COUNT(*) FROM livros").fetchone()[0]
        exemplares_disponiveis = conn.execute(
            "SELECT COALESCE(SUM(disponiveis), 0) FROM livros"
        ).fetchone()[0]
        ativos = conn.execute(
            "SELECT COUNT(*) FROM emprestimos WHERE data_devolucao IS NULL"
        ).fetchone()[0]
        atrasados = conn.execute(
            """
            SELECT COUNT(*)
            FROM emprestimos
            WHERE data_devolucao IS NULL AND data_prevista < ?
            """,
            (hoje,),
        ).fetchone()[0]
        return {
            "titulos": int(titulos),
            "exemplares_disponiveis": int(exemplares_disponiveis),
            "ativos": int(ativos),
            "atrasados": int(atrasados),
        }
    finally:
        conn.close()


def listar_atrasados_painel() -> list[dict]:
    """Lista empréstimos atrasados (ativos com data_prevista < hoje) com dias de atraso."""
    hoje = date.today()
    hoje_iso = hoje.isoformat()
    conn = conectar()
    try:
        linhas = conn.execute(
            """
            SELECT
                e.id,
                l.titulo AS livro_titulo,
                le.nome AS leitor_nome,
                e.data_prevista
            FROM emprestimos e
            JOIN livros l ON l.id = e.livro_id
            JOIN leitores le ON le.id = e.leitor_id
            WHERE e.data_devolucao IS NULL AND e.data_prevista < ?
            ORDER BY e.data_prevista ASC, e.id DESC
            """,
            (hoje_iso,),
        ).fetchall()
    finally:
        conn.close()

    resultado: list[dict] = []
    for linha in linhas:
        try:
            data_prevista = date.fromisoformat(linha["data_prevista"])
            dias_atraso = (hoje - data_prevista).days
        except Exception:
            dias_atraso = 0
        resultado.append(
            {
                "id": linha["id"],
                "leitor_nome": linha["leitor_nome"],
                "livro_titulo": linha["livro_titulo"],
                "dias_atraso": int(dias_atraso),
            }
        )
    return resultado


def listar_emprestimos_recentes_painel(limite: int = 5) -> list[sqlite3.Row]:
    """Lista os empréstimos mais recentes (por id desc) com dados para exibição."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT
                e.id,
                l.titulo AS livro_titulo,
                le.nome AS leitor_nome,
                e.data_emprestimo,
                e.data_prevista,
                e.data_devolucao,
                CASE
                    WHEN e.data_devolucao IS NOT NULL THEN 'Devolvido'
                    WHEN e.data_prevista < ? THEN 'Atrasado'
                    ELSE 'No prazo'
                END AS status
            FROM emprestimos e
            JOIN livros l ON l.id = e.livro_id
            JOIN leitores le ON le.id = e.leitor_id
            ORDER BY e.id DESC
            LIMIT ?
            """,
            (date.today().isoformat(), int(limite)),
        ).fetchall()
    finally:
        conn.close()


def listar_livros_disponiveis() -> list[sqlite3.Row]:
    """Lista apenas livros com pelo menos 1 exemplar disponível."""
    conn = conectar()
    try:
        return conn.execute(
            """
            SELECT id, titulo, autor, disponiveis, exemplares
            FROM livros
            WHERE disponiveis > 0
            ORDER BY titulo COLLATE NOCASE
            """
        ).fetchall()
    finally:
        conn.close()


def registrar_emprestimo(livro_id: int, leitor_id: int) -> tuple[bool, str]:
    """Registra empréstimo (14 dias) e baixa 1 exemplar em um único commit."""
    hoje = date.today()
    data_emprestimo = hoje.isoformat()
    data_prevista = (hoje + timedelta(days=PRAZO_EMPRESTIMO_DIAS)).isoformat()

    conn = conectar()
    try:
        with conn:
            livro = conn.execute(
                """
                SELECT id, titulo, disponiveis
                FROM livros
                WHERE id = ?
                """,
                (livro_id,),
            ).fetchone()
            if livro is None:
                return False, "Livro não encontrado."
            if livro["disponiveis"] < 1:
                return (
                    False,
                    f'O livro "{livro["titulo"]}" não possui exemplar disponível.',
                )

            leitor = conn.execute(
                """
                SELECT id, nome
                FROM leitores
                WHERE id = ?
                """,
                (leitor_id,),
            ).fetchone()
            if leitor is None:
                return False, "Leitor não encontrado."

            ativos = conn.execute(
                """
                SELECT COUNT(*)
                FROM emprestimos
                WHERE leitor_id = ? AND data_devolucao IS NULL
                """,
                (leitor_id,),
            ).fetchone()[0]
            if ativos >= MAX_EMPRESTIMOS_ATIVOS:
                return (
                    False,
                    f'O leitor "{leitor["nome"]}" já possui {MAX_EMPRESTIMOS_ATIVOS} '
                    "empréstimos ativos.",
                )

            atualizado = conn.execute(
                """
                UPDATE livros
                SET disponiveis = disponiveis - 1
                WHERE id = ? AND disponiveis > 0
                """,
                (livro_id,),
            )
            if atualizado.rowcount != 1:
                return (
                    False,
                    f'O livro "{livro["titulo"]}" não possui exemplar disponível.',
                )

            conn.execute(
                """
                INSERT INTO emprestimos (
                    livro_id, leitor_id, data_emprestimo, data_prevista, data_devolucao
                )
                VALUES (?, ?, ?, ?, NULL)
                """,
                (livro_id, leitor_id, data_emprestimo, data_prevista),
            )
            return True, ""
    finally:
        conn.close()


def registrar_devolucao(emprestimo_id: int) -> tuple[bool, str, bool]:
    """Registra devolução com data de hoje e soma 1 exemplar no mesmo commit.

    Retorna (sucesso, mensagem_erro, encontrado).
    """
    hoje = date.today().isoformat()
    conn = conectar()
    try:
        with conn:
            emprestimo = conn.execute(
                """
                SELECT id, livro_id, data_devolucao
                FROM emprestimos
                WHERE id = ?
                """,
                (emprestimo_id,),
            ).fetchone()
            if emprestimo is None:
                return False, "Empréstimo não encontrado.", False

            if emprestimo["data_devolucao"] is not None:
                return False, "Este empréstimo já foi devolvido.", True

            atualizado = conn.execute(
                """
                UPDATE emprestimos
                SET data_devolucao = ?
                WHERE id = ? AND data_devolucao IS NULL
                """,
                (hoje, emprestimo_id),
            )
            if atualizado.rowcount != 1:
                return False, "Este empréstimo já foi devolvido.", True

            conn.execute(
                """
                UPDATE livros
                SET disponiveis = disponiveis + 1
                WHERE id = ? AND disponiveis < exemplares
                """,
                (emprestimo["livro_id"],),
            )
            return True, "", True
    finally:
        conn.close()
