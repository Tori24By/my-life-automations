# Cache & Temp Cleaner

Limpa caches de browsers (Chrome, Edge, Firefox), arquivos temporários do Windows (`%TEMP%`), e thumbnails do Explorer. Modo scan mostra o tamanho de cada cache sem apagar.

## Como usar
```bash
# Scan: ver tamanho dos caches
python cleaner_cache.py --scan

# Limpar tudo (temp > 7 dias + caches de browser + thumbnails)
python cleaner_cache.py

# Customizar idade mínima para temp
python cleaner_cache.py --max-age-days 3

# Dry run
python cleaner_cache.py --dry-run
```
