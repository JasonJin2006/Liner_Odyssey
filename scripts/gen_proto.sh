#!/bin/bash
# Protobuf 代码生成脚本
# 使用前请确保已安装 grpcio-tools

set -e

PROTO_DIR="$(cd "$(dirname "$0")/../proto" && pwd)"
OUTPUT_DIR="$(cd "$(dirname "$0")/../backend" && pwd)"

echo "=== 生成 Protobuf 代码 ==="
echo "Proto 目录: $PROTO_DIR"
echo "输出目录: $OUTPUT_DIR"

# Python gRPC 代码
python -m grpc_tools.protoc \
    -I"$PROTO_DIR" \
    --python_out="$OUTPUT_DIR" \
    --grpc_python_out="$OUTPUT_DIR" \
    "$PROTO_DIR"/*.proto

# 重命名 .py 文件为相对 import
for f in "$OUTPUT_DIR"/*_pb2*.py; do
    sed -i 's/^from \([a-z]\+_pb2\)/from . \1/' "$f" 2>/dev/null || true
done

echo "=== 生成完成 ==="
echo "输出文件:"
ls -la "$OUTPUT_DIR"/*_pb2*.py 2>/dev/null || echo "(无输出)"
