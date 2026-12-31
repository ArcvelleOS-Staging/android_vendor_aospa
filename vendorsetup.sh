# Shebang is intentionally missing - do not run as a script

# Override host metadata to match Google builds and avoid host leaks
export BUILD_USERNAME=android-build
if [ -z "$BUILD_HOSTNAME" ]; then
    _arc_hex="$(openssl rand -hex 8 2>/dev/null)"
    _arc_alpha="$(LC_ALL=C tr -dc 'a-z0-9' </dev/urandom 2>/dev/null | head -c 4)"
    export BUILD_HOSTNAME="r-${_arc_hex:-0000000000000000}-${_arc_alpha:-0000}"
    unset _arc_hex _arc_alpha
fi
if [ -z "$BUILD_NUMBER" ]; then
    export BUILD_NUMBER="$(date -u +%s)"
fi
