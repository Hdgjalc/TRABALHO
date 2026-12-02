# Sistema de Gerenciamento de Chamados de Suporte Técnico
Sistema web para abertura e acompanhamento de chamados de suporte técnico utilizando
persistência poliglota: **SQLite** (banco relacional) para dados estruturados e
**MongoDB Atlas** (banco documental NoSQL) para o histórico de atendimentos.
## Tecnologias Utilizadas
- **Backend:** Python 3, Flask
- **Banco Relacional (SQL):** SQLite3
- **Banco Documental (NoSQL):** MongoDB Atlas (PyMongo)
- **Frontend:** HTML5, Bootstrap 5
## Estrutura dos Bancos de Dados
- **SQLite (`chamados.db`):** Tabelas `usuarios`, `categorias` e `chamados`
relacionadas via chaves primárias e estrangeiras.
- **MongoDB (`suporte_tecnico.historicos`):** Documentos contendo `chamado_id`, `data`,
`responsavel`, `acao` e `observacoes`.
## Como Executar o Projeto
1. Clone este repositório:
```bash

git clone [https://github.com/SEU-USUARIO/sistema-
chamados.git](https://github.com/SEU-USUARIO/sistema-chamados.git)

cd sistema-chamados