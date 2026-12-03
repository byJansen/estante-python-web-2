# Regras do Projeto Estante

Sistema de biblioteca comunitária construído passo a passo em Flask.

## Regras obrigatórias

1. **Stack fixa:** Flask + Jinja + `sqlite3`. Sem ORM, JavaScript, framework de CSS ou biblioteca nova além do que está em `requirements.txt`.
2. **SQL centralizado:** Todo SQL fica em `banco.py`, sempre usando placeholder `?`.
3. **Visual e CSS:** Toda tela nova usa apenas as classes do `static/style.css`. Nada de `style` inline no HTML nem cor fora do `:root`.
4. **Escopo por entrega:** Uma entrega por prompt; não refatore o que já funciona.
5. **Proteção do banco:** Depois desta fundação, não execute scripts que alterem o `estante.db`. Os testes no navegador são feitos pelo usuário.
6. **Fechamento de entrega:** Ao terminar cada entrega, confira a sintaxe dos arquivos modificados, explique o diff por arquivo e pare.
