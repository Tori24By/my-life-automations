# Disk Space Sentinel

Monitora o espaço livre em disco, identifica as maiores pastas e arquivos individuais, mantém um histórico de tendência em CSV e alerta quando o espaço livre cai abaixo do threshold.

## Estrutura do projeto
- `sentinel.py`: CLI com monitoramento, histórico e alertas
- `shared/notifier.py`: toast nativo do Windows com fallback Tkinter
- `tests/test_sentinel.py`: testes unitários com `pytest`
- `disk_history.csv`: histórico automático de leituras (gerado em cada execução)
- `assets/icon.png`: ícone opcional para o toast

## Como usar
```bash
# Check padrão (alerta se < 15% livre)
python sentinel.py

# Customizar threshold e pastas
python sentinel.py --min-free-pct 20 --scan-folder "D:\Projetos" --top-n 10

# Listar os 10 maiores arquivos
python sentinel.py --top-files 10

# Dry run (sem notificação nem histórico)
python sentinel.py --dry-run

# Ver histórico de tendência (últimas 20 leituras)
python sentinel.py --history 20

# Silencioso com notificação forçada
python sentinel.py --quiet --notify
```

## Flags
| Flag | Descrição |
|---|---|
| `--drive` | Drive a monitorar (padrão: `C:/`) |
| `--scan-folder` | Pasta para análise de subpastas e arquivos (padrão: `~/Downloads`) |
| `--min-free-pct` | Percentual mínimo de espaço livre para alertar (padrão: `15.0`) |
| `--top-n` | Quantidade de maiores pastas a listar (padrão: `5`) |
| `--top-files` | Quantidade de maiores arquivos a listar (padrão: `10`) |
| `--history [N]` | Exibe as últimas N leituras do histórico (padrão: `10`) |
| `--dry-run` | Simula sem notificar nem salvar histórico |
| `--quiet` | Suprime saída no console (mantém log em arquivo) |
| `--notify` | Força notificação mesmo com `--quiet` |
