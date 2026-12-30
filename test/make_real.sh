#!/bin/sh
# The fork's own Python (anki, aqt, _aqt from the app) with a stock Linux
# engine, so its classes can be imported off the phone.
#   sh make_real.sh /path/to/Payload/Kioku.app [/path/to/out]
set -e
APP="$1"; OUT="${2:-$(cd "$(dirname "$0")/.." && pwd)/work/real}"
rm -rf "$OUT"; mkdir -p "$OUT/wheel" "$OUT/site" "$OUT/dl"
pip download "anki${ANKI_STOCK:+==$ANKI_STOCK}" --no-deps -d "$OUT/dl" -q  # ANKI_STOCK: the stock version to match (e.g. 26.11b1)
unzip -q "$OUT"/dl/anki-*.whl -d "$OUT/wheel"
cp -r "$APP/app_packages/anki" "$APP/app_packages/aqt" "$APP/app_packages/_aqt" "$OUT/site/"
find "$OUT/site" -name __pycache__ -prune -exec rm -rf {} +
cp "$OUT/wheel/anki/_rsbridge.so" "$OUT/site/anki/"
# fork build 126 (Kioku build 19) asks its engine for per-open collection handles,
# which the stock engine lacks: the tests share the one backend instead
sed -i "s/handle._backend = self._backend.new_collection_handle()/handle._backend = (self._backend.new_collection_handle() if hasattr(self._backend, 'new_collection_handle') else self._backend)/" "$OUT/site/anki/_backend.py"
# the engine checks that its build matches the Python's
HASH=$(python3 -c "import sys; sys.path.insert(0, '$OUT/wheel'); from anki import _rsbridge; print(_rsbridge.buildhash())")
sed -i "s/^buildhash = .*/buildhash = '$HASH'/" "$OUT/site/anki/buildinfo.py"
pip install --break-system-packages -q PyQt6 PyQt6-WebEngine orjson decorator flask-cors send2trash waitress markdown beautifulsoup4 requests protobuf
echo "made $OUT/site (engine $HASH)"
