# Organizador Automático de Downloads

Script em Python (`pathlib` + `shutil`) que varre a pasta `Downloads`, separa arquivos por categoria em subpastas, evita sobrescrita adicionando sufixos (`_1`, `_2`...), registra auditoria em `organizer.log` e exibe uma notificação amigável e fofa no Windows.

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
```
2. Execute o script:
   ```bash
   python organizador_downloads.py
```
3. Para mover arquivos de verdade, defina `DRY_RUN = False` no código.
