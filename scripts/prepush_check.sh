#!/bin/sh
# Pre-push safety check. Run before every push (also installed as .git/hooks/pre-push).
# Fails if: a .env/secrets file is tracked, raw data is tracked, a key-like string is tracked, or a tracked file > 5 MB.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
fail=0
files=$(git ls-files)
for f in $files; do
  case "$f" in
    .env|.env.*) [ "$f" = ".env.example" ] || { echo "BLOCK: tracked secret file $f"; fail=1; } ;;
    *secrets.toml) echo "BLOCK: tracked secrets file $f"; fail=1 ;;
    data/*|cache/*|*.parquet) echo "BLOCK: tracked raw data $f"; fail=1 ;;
  esac
  if [ -f "$f" ]; then
    size=$(wc -c < "$f" | tr -d ' ')
    [ "$size" -gt 5242880 ] && { echo "BLOCK: $f is larger than 5 MB ($size bytes)"; fail=1; }
  fi
done
# key-like strings: CoinGecko keys start with CG-; also any non-empty COINGECKO_API_KEY assignment
if git grep -nIE 'CG-[A-Za-z0-9]{16,}' -- . ':!scripts/prepush_check.sh' >/dev/null 2>&1; then
  echo "BLOCK: CoinGecko-key-like string found:"; git grep -lIE 'CG-[A-Za-z0-9]{16,}' -- . ':!scripts/prepush_check.sh'; fail=1; fi
if git grep -nIE 'COINGECKO_API_KEY *= *["'\'']?[A-Za-z0-9-]{8,}' -- . ':!scripts/prepush_check.sh' >/dev/null 2>&1; then
  echo "BLOCK: non-empty COINGECKO_API_KEY assignment in:"; git grep -lIE 'COINGECKO_API_KEY *= *["'\'']?[A-Za-z0-9-]{8,}' -- . ':!scripts/prepush_check.sh'; fail=1; fi
# RPC endpoints with keys (Helius etc.) and any non-empty SOLANA_RPC_URL assignment (filenames only, never the match)
for pat in 'api[-_]?key=[A-Za-z0-9-]{8,}' 'SOLANA_RPC_URL *= *["'\'']?[a-z]+://' '(helius-rpc|helius)\.[a-z]+/[^ ]*[?&][a-z-]*key='; do
  if git grep -qIE "$pat" -- . ':!scripts/prepush_check.sh' 2>/dev/null; then
    echo "BLOCK: RPC-key-like string in:"; git grep -lIE "$pat" -- . ':!scripts/prepush_check.sh'; fail=1; fi
done
if git grep -nIE '(api[_-]?key|secret|token)["'\'' ]*[:=] *["'\''][A-Za-z0-9_\-]{24,}["'\'']' -- . ':!scripts/prepush_check.sh' >/dev/null 2>&1; then
  echo "BLOCK: generic secret-like assignment in:"; git grep -lIE '(api[_-]?key|secret|token)["'\'' ]*[:=] *["'\''][A-Za-z0-9_\-]{24,}["'\'']' -- . ':!scripts/prepush_check.sh'; fail=1; fi
[ $fail -eq 0 ] && echo "prepush_check: OK ($(echo "$files" | wc -l | tr -d ' ') tracked files)"
exit $fail
