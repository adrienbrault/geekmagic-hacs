#!/bin/bash
# Pre-commit hook to ensure frontend dist is staged when source changes.
# *.test.ts files are not part of the bundle, so changing one needs no rebuild.

staged=$(git diff --cached --name-only)

# Any bundled source file staged?
if ! echo "$staged" | grep "frontend/src/" | grep -v -q "\.test\.ts$"; then
    exit 0
fi

# Check if dist is also staged
if ! echo "$staged" | grep -q "frontend/dist/"; then
    echo "ERROR: Frontend source changed but dist/ not staged."
    echo ""
    echo "Run the following commands to build and stage:"
    echo "  cd custom_components/geekmagic/frontend"
    echo "  npm run build"
    echo "  git add custom_components/geekmagic/frontend/dist/"
    exit 1
fi

exit 0