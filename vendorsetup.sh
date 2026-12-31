# Shebang is intentionally missing - do not run as a script

# Override host metadata to match Google builds and avoid host leaks
export BUILD_USERNAME=android-build
if [ -z "$BUILD_HOSTNAME" ]; then
    export BUILD_HOSTNAME="$(openssl rand -hex 6 2>/dev/null || od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"
fi
if [ -z "$BUILD_NUMBER" ]; then
    export BUILD_NUMBER="$(date -u +%s)"
fi
