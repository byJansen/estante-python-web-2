"""Aplicação principal do sistema Estante."""

import os
from datetime import date, timedelta
from functools import wraps
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import banco

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "estante-chave-desenvolvimento"


def login_required(f):
    """Exige autenticação para acessar a rota protegida."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "usuario" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated_function


@app.template_filter("data_br")
def formatar_data_br(data_iso: str | None) -> str:
    """Formata datas do banco (AAAA-MM-DD) para dd/mm/aaaa em um único lugar."""
    if not data_iso:
        return "—"
    return date.fromisoformat(data_iso).strftime("%d/%m/%Y")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Exibe o formulário de login e autentica o usuário."""
    if "usuario" in session:
        return redirect(url_for("painel"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        senha = request.form.get("senha", "")
        usuario = banco.buscar_usuario_por_nome(nome)
        if usuario is None or not check_password_hash(usuario["senha_hash"], senha):
            flash("Usuário ou senha inválidos.", "erro")
            return render_template("login.html", nome=nome)

        session["usuario"] = usuario["nome"]
        return redirect(url_for("painel"))

    return render_template("login.html", nome="")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """Encerra a sessão do usuário."""
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def painel():
    """Exibe o painel com indicadores e listas de atrasados/mais recentes."""
    resumo = banco.obter_resumo_painel()
    atrasados = banco.listar_atrasados_painel()
    recentes = banco.listar_emprestimos_recentes_painel(limite=5)
    return render_template(
        "painel.html",
        pagina_ativa="painel",
        resumo=resumo,
        atrasados=atrasados,
        recentes=recentes,
    )


@app.route("/livros")
def livros():
    """Exibe a listagem e busca do acervo de livros."""
    busca = request.args.get("q", "").strip()
    lista_livros = banco.listar_livros(busca)
    return render_template(
        "livros.html",
        pagina_ativa="acervo",
        livros=lista_livros,
        busca=busca,
    )


def _validar_formulario_livro(form) -> tuple[dict, tuple[str, str, int, int] | None, list[str]]:
    """Valida os campos do formulário de livro e preserva o que foi digitado."""
    titulo = form.get("titulo", "").strip()
    autor = form.get("autor", "").strip()
    ano_texto = form.get("ano", "").strip()
    exemplares_texto = form.get("exemplares", "").strip()

    dados = {
        "titulo": form.get("titulo", ""),
        "autor": form.get("autor", ""),
        "ano": form.get("ano", ""),
        "exemplares": form.get("exemplares", ""),
    }

    erros = []
    if not titulo:
        erros.append("O título é obrigatório.")
    if not autor:
        erros.append("O autor é obrigatório.")

    ano = None
    if not ano_texto:
        erros.append("O ano é obrigatório.")
    else:
        try:
            ano = int(ano_texto)
            if ano <= 0:
                erros.append("Informe um ano válido.")
        except ValueError:
            erros.append("O ano deve ser um número inteiro.")

    exemplares = None
    try:
        exemplares = int(exemplares_texto)
        if exemplares < 1:
            erros.append("A quantidade de exemplares deve ser pelo menos 1.")
    except ValueError:
        erros.append("A quantidade de exemplares deve ser um número inteiro (pelo menos 1).")

    if erros:
        return dados, None, erros

    return dados, (titulo, autor, ano, exemplares), []


@app.route("/livros/novo", methods=["GET", "POST"])
@login_required
def novo_livro():
    """Exibe o formulário e cadastra um novo livro no acervo."""
    dados = {"titulo": "", "autor": "", "ano": "", "exemplares": "1"}

    if request.method == "POST":
        dados, valores, erros = _validar_formulario_livro(request.form)
        if erros:
            for erro in erros:
                flash(erro, "erro")
            return render_template(
                "livro_form.html",
                pagina_ativa="acervo",
                modo="novo",
                livro_id=None,
                dados=dados,
            )

        titulo, autor, ano, exemplares = valores
        banco.criar_livro(titulo, autor, ano, exemplares)
        flash("Livro cadastrado com sucesso.", "sucesso")
        return redirect(url_for("livros"))

    return render_template(
        "livro_form.html",
        pagina_ativa="acervo",
        modo="novo",
        livro_id=None,
        dados=dados,
    )


@app.route("/livros/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar_livro(id: int):
    """Exibe o formulário preenchido e atualiza um livro existente."""
    livro = banco.buscar_livro_por_id(id)
    if livro is None:
        abort(404)

    if request.method == "POST":
        dados, valores, erros = _validar_formulario_livro(request.form)
        if erros:
            for erro in erros:
                flash(erro, "erro")
            return render_template(
                "livro_form.html",
                pagina_ativa="acervo",
                modo="editar",
                livro_id=id,
                dados=dados,
            )

        titulo, autor, ano, exemplares = valores
        atualizado, mensagem_erro = banco.atualizar_livro(
            id, titulo, autor, ano, exemplares
        )
        if not atualizado:
            flash(mensagem_erro, "erro")
            return render_template(
                "livro_form.html",
                pagina_ativa="acervo",
                modo="editar",
                livro_id=id,
                dados=dados,
            )

        flash("Livro atualizado com sucesso.", "sucesso")
        return redirect(url_for("livros"))

    dados = {
        "titulo": livro["titulo"],
        "autor": livro["autor"],
        "ano": livro["ano"],
        "exemplares": livro["exemplares"],
    }
    return render_template(
        "livro_form.html",
        pagina_ativa="acervo",
        modo="editar",
        livro_id=id,
        dados=dados,
    )


@app.route("/livros/<int:id>/excluir", methods=["GET", "POST"])
@login_required
def excluir_livro(id: int):
    """Exibe a página de confirmação e exclui o livro se não houver empréstimos."""
    livro = banco.buscar_livro_por_id(id)
    if livro is None:
        abort(404)

    total_emprestimos = banco.contar_emprestimos_livro(id)

    if request.method == "POST":
        excluido, mensagem_erro = banco.excluir_livro(id)
        if not excluido:
            flash(mensagem_erro, "erro")
            return redirect(url_for("excluir_livro", id=id))

        flash(f'Livro "{livro["titulo"]}" excluído do acervo.', "erro")
        return redirect(url_for("livros"))

    return render_template(
        "livro_excluir.html",
        pagina_ativa="acervo",
        livro=livro,
        total_emprestimos=total_emprestimos,
    )


def _validar_formulario_leitor(form) -> tuple[dict, tuple[str, str, str] | None, list[str]]:
    """Valida os campos do formulário de leitor e preserva o que foi digitado."""
    nome = form.get("nome", "").strip()
    email = form.get("email", "").strip()
    telefone = form.get("telefone", "").strip()

    dados = {
        "nome": form.get("nome", ""),
        "email": form.get("email", ""),
        "telefone": form.get("telefone", ""),
    }

    erros = []
    if not nome:
        erros.append("O nome é obrigatório.")
    if not email:
        erros.append("O e-mail é obrigatório.")
    elif "@" not in email:
        erros.append("Informe um e-mail válido.")

    if erros:
        return dados, None, erros

    return dados, (nome, email, telefone), []


@app.route("/leitores")
@login_required
def leitores():
    """Exibe a listagem e busca por nome dos leitores."""
    busca = request.args.get("q", "").strip()
    lista_leitores = banco.listar_leitores(busca)
    return render_template(
        "leitores.html",
        pagina_ativa="leitores",
        leitores=lista_leitores,
        busca=busca,
    )


@app.route("/leitores/novo", methods=["GET", "POST"])
@login_required
def novo_leitor():
    """Exibe o formulário e cadastra um novo leitor."""
    dados = {"nome": "", "email": "", "telefone": ""}

    if request.method == "POST":
        dados, valores, erros = _validar_formulario_leitor(request.form)
        if erros:
            for erro in erros:
                flash(erro, "erro")
            return render_template(
                "leitor_form.html",
                pagina_ativa="leitores",
                modo="novo",
                leitor_id=None,
                dados=dados,
            )

        nome, email, telefone = valores
        criado, _, mensagem_erro = banco.criar_leitor(nome, email, telefone)
        if not criado:
            flash(mensagem_erro, "erro")
            return render_template(
                "leitor_form.html",
                pagina_ativa="leitores",
                modo="novo",
                leitor_id=None,
                dados=dados,
            )

        flash("Leitor cadastrado com sucesso.", "sucesso")
        return redirect(url_for("leitores"))

    return render_template(
        "leitor_form.html",
        pagina_ativa="leitores",
        modo="novo",
        leitor_id=None,
        dados=dados,
    )


@app.route("/leitores/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar_leitor(id: int):
    """Exibe o formulário preenchido e atualiza um leitor existente."""
    leitor = banco.buscar_leitor_por_id(id)
    if leitor is None:
        abort(404)

    if request.method == "POST":
        dados, valores, erros = _validar_formulario_leitor(request.form)
        if erros:
            for erro in erros:
                flash(erro, "erro")
            return render_template(
                "leitor_form.html",
                pagina_ativa="leitores",
                modo="editar",
                leitor_id=id,
                dados=dados,
            )

        nome, email, telefone = valores
        atualizado, mensagem_erro = banco.atualizar_leitor(id, nome, email, telefone)
        if not atualizado:
            flash(mensagem_erro, "erro")
            return render_template(
                "leitor_form.html",
                pagina_ativa="leitores",
                modo="editar",
                leitor_id=id,
                dados=dados,
            )

        flash("Leitor atualizado com sucesso.", "sucesso")
        return redirect(url_for("leitores"))

    dados = {
        "nome": leitor["nome"],
        "email": leitor["email"],
        "telefone": leitor["telefone"],
    }
    return render_template(
        "leitor_form.html",
        pagina_ativa="leitores",
        modo="editar",
        leitor_id=id,
        dados=dados,
    )


@app.route("/leitores/<int:id>/excluir", methods=["GET", "POST"])
@login_required
def excluir_leitor(id: int):
    """Exibe a página de confirmação e exclui o leitor se não houver empréstimos."""
    leitor = banco.buscar_leitor_por_id(id)
    if leitor is None:
        abort(404)

    total_emprestimos = banco.contar_emprestimos_leitor(id)

    if request.method == "POST":
        excluido, mensagem_erro = banco.excluir_leitor(id)
        if not excluido:
            flash(mensagem_erro, "erro")
            return redirect(url_for("excluir_leitor", id=id))

        flash(f'Leitor "{leitor["nome"]}" excluído.', "erro")
        return redirect(url_for("leitores"))

    return render_template(
        "leitor_excluir.html",
        pagina_ativa="leitores",
        leitor=leitor,
        total_emprestimos=total_emprestimos,
    )


@app.route("/emprestimos")
@login_required
def emprestimos():
    """Exibe a listagem de empréstimos com filtro por status."""
    status_solicitado = request.args.get("status", "todos").strip().lower()
    filtros_validos = {"todos", "ativos", "atrasados", "devolvidos"}
    status_atual = (
        status_solicitado if status_solicitado in filtros_validos else "todos"
    )

    lista_emprestimos = banco.listar_emprestimos(status_atual)
    return render_template(
        "emprestimos.html",
        pagina_ativa="emprestimos",
        emprestimos=lista_emprestimos,
        status_atual=status_atual,
    )


@app.route("/emprestimos/novo", methods=["GET", "POST"])
@login_required
def novo_emprestimo():
    """Exibe o formulário e registra um novo empréstimo com prazo de 14 dias."""
    data_prevista = (
        date.today() + timedelta(days=banco.PRAZO_EMPRESTIMO_DIAS)
    ).isoformat()
    livro_id_selecionado = ""
    leitor_id_selecionado = ""

    if request.method == "POST":
        livro_id_selecionado = request.form.get("livro_id", "").strip()
        leitor_id_selecionado = request.form.get("leitor_id", "").strip()

        erros = []
        try:
            livro_id = int(livro_id_selecionado)
        except ValueError:
            livro_id = None
            erros.append("Selecione um livro válido.")

        try:
            leitor_id = int(leitor_id_selecionado)
        except ValueError:
            leitor_id = None
            erros.append("Selecione um leitor válido.")

        if not erros:
            registrado, mensagem_erro = banco.registrar_emprestimo(livro_id, leitor_id)
            if registrado:
                flash("Empréstimo registrado com sucesso.", "sucesso")
                return redirect(url_for("emprestimos"))
            erros.append(mensagem_erro)

        for erro in erros:
            flash(erro, "erro")

    return render_template(
        "emprestimo_form.html",
        pagina_ativa="emprestimos",
        livros=banco.listar_livros_disponiveis(),
        leitores=banco.listar_leitores(),
        data_prevista=data_prevista,
        livro_id_selecionado=livro_id_selecionado,
        leitor_id_selecionado=leitor_id_selecionado,
    )


@app.route("/emprestimos/<int:id>/devolver", methods=["POST"])
@login_required
def devolver_emprestimo(id: int):
    """Registra a devolução de um empréstimo ativo via POST."""
    devolvido, mensagem_erro, encontrado = banco.registrar_devolucao(id)
    if not encontrado:
        abort(404)

    if not devolvido:
        flash(mensagem_erro, "erro")
        return redirect(url_for("emprestimos"))

    flash("Devolução registrada com sucesso.", "sucesso")
    return redirect(url_for("emprestimos"))


if __name__ == "__main__":
    app.run(debug=True)
