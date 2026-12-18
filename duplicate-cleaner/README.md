# Detector de Duplicatas e Órfãos (`duplicate-cleaner`)

Script em Python que encontra arquivos duplicados por conteúdo (tamanho + SHA-256) e downloads temporários antigos (`.crdownload`, `.part`, `.tmp`), movendo tudo para `_Review/` sem apagar nada automaticamente.

## Como usar
```bash
# Simular
python cleaner.py --dry-run

# Limpar uma pasta específica com aviso mesmo em --quiet
python cleaner.py --folder "C:\caminho\para\pasta" --orphan-days 3 --quiet --notify

# Rodar testes
pytest -v
