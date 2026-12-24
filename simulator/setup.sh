#!/bin/bash
# Fetch the simulator released with LeakyHammer, apply our patch, and build it. Needs git, cmake 3.14+, and a C++20 compiler.
set -e
cd "$(dirname "$0")"
COMMIT=b2ef9adb4649f60c418b43f667c0927cf4ca6a3e
DIR=gem5/ext/ramulator2/ramulator2
if [ ! -d LeakyHammer ]; then
  git clone --filter=blob:none --no-checkout https://github.com/CMU-SAFARI/LeakyHammer.git
  git -C LeakyHammer config core.autocrlf false
  git -C LeakyHammer sparse-checkout set $DIR
  git -C LeakyHammer checkout -q $COMMIT
  git -C LeakyHammer apply --whitespace=nowarn "$PWD/pool.patch"
fi
cmake -S LeakyHammer/$DIR -B LeakyHammer/$DIR/build -DCMAKE_BUILD_TYPE=Release
cmake --build LeakyHammer/$DIR/build -j "${JOBS:-4}"
