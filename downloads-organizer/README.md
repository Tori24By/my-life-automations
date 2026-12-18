# Organizador Automático de Downloads

<<<<<<< HEAD
Automação em Python (`pathlib` + `shutil`) que varre uma pasta (por padrão `~/Downloads`), separa arquivos por categoria em subpastas, evita sobrescrita adicionando sufixos (`_1`, `_2`...), registra auditoria em `organizer.log` e exibe uma notificação amigável e personalizada no Windows.

## Estrutura do projeto
- `organizer.py`: CLI (`argparse`), categorias, movimentação segura, resumo e logging
- `notifier.py`: toast nativo do Windows (`winotify`) com ações + fallback em card Tkinter
- `tests/test_organizer.py`: testes unitários com `pytest`
=======
Automação em Python (`pathlib` + `shutil`) que varre a pasta `Downloads`, separa arquivos por categoria em subpastas, evita sobrescrita adicionando sufixos (`_1`, `_2`...), registra auditoria em `organizer.log` e exibe uma notificação amigável e personalizada no Windows.

## Estrutura do projeto
- `organizer.py`: categorias, movimentação segura, resumo e logging
- `notifier.py`: toast nativo do Windows (`winotify`) com ações + fallback em card Tkinter
>>>>>>> d9cb2daec0294902bb76644083195853cb9ba409
- `assets/icon.png`: ícone opcional para o toast
- `requirements.txt`: dependências opcionais/leves

## Categorias padrão
- **Docs**: `.pdf`, `.docx`, `.doc`, `.xlsx`, `.pptx`, `.txt`, `.md`
- **Images**: `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.svg`
- **Archives**: `.zip`, `.rar`, `.7z`
- **Installers**: `.exe`, `.msi`
- **Code**: `.py`, `.java`, `.sql`, `.html`, `.css`, `.js`, `.json`
- **Others**: demais extensões

## Como usar
1. Instale a dependência de notificação (opcional, com fallback para `tkinter`):
   ```bash
   pip install -r requirements.txt
