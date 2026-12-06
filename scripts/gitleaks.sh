#!/bin/sh
# Install the pinned gitleaks binary when it is missing, then scan this repo.
set -eu
cd "$(dirname "$0")/.."
root=$(pwd)
version=8.30.1
bin="$root/bin/gitleaks"

if [ ! -x "$bin" ]; then
  if command -v gitleaks >/dev/null 2>&1; then
    bin=$(command -v gitleaks)
  else
    os=$(uname -s | tr '[:upper:]' '[:lower:]')
    case "$(uname -m)" in
      x86_64) arch=x64 ;;
      aarch64|arm64) arch=arm64 ;;
      *)
        echo "gitleaks: unsupported arch $(uname -m)" >&2
        exit 1
        ;;
    esac
    name="gitleaks_${version}_${os}_${arch}.tar.gz"
    url="https://github.com/gitleaks/gitleaks/releases/download/v${version}/${name}"
    tmp=$(mktemp -d)
    mkdir -p "$root/bin"
    curl -fsSL -o "$tmp/$name" "$url"
    curl -fsSL -o "$tmp/checksums.txt" \
      "https://github.com/gitleaks/gitleaks/releases/download/v${version}/gitleaks_${version}_checksums.txt"
    expected=$(awk -v n="$name" '$2 == n { print $1 }' "$tmp/checksums.txt")
    actual=$(sha256sum "$tmp/$name" | awk '{ print $1 }')
    if [ -z "$expected" ] || [ "$expected" != "$actual" ]; then
      echo "gitleaks: checksum mismatch" >&2
      rm -rf "$tmp"
      exit 1
    fi
    tar -xzf "$tmp/$name" -C "$tmp" gitleaks
    install -m 0755 "$tmp/gitleaks" "$root/bin/gitleaks"
    rm -rf "$tmp"
    bin="$root/bin/gitleaks"
  fi
fi

exec "$bin" detect --source "$root" --redact --no-banner --exit-code 1
