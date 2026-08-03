# Open Design 桌面版调用指南

## MCP 配置（已从 OD 桌面版获取，粘贴到 Claude Code 的 MCP 配置中）

```json
{
  "mcpServers": {
    "open-design": {
      "command": "C:\\Users\\MrMW\\AppData\\Roaming\\Open Design\\en\\72e444e6d28848be\\Open Design.exe",
      "args": [
        "C:\\Users\\MrMW\\AppData\\Roaming\\Open Design\\launcher\\channels\\stable\\namespaces\\release-stable-win\\versions\\0.16.0\\payload\\resources\\app\\prebundled\\daemon\\daemon-cli.mjs",
        "mcp"
      ],
      "env": {
        "OD_DATA_DIR": "C:\\Users\\MrMW\\AppData\\Roaming\\Open Design\\namespaces\\release-stable-win\\data",
        "OD_SIDECAR_IPC_PATH": "\\\\.\\pipe\\open-design-release-stable-win-daemon",
        "ELECTRON_RUN_AS_NODE": "1"
      }
    }
  }
}
```

## Claude Code 集成步骤

1. **先把上面的 MCP 配置加到 Claude Code 的 MCP 配置文件中**（通常在 `~/.config/claude-code/config.json` 或类似位置）

2. **确认 OD 桌面版已打开且 daemon 在运行**：
   ```bash
   curl -s od://app/api/health | jq
   ```

3. **之后就可以在对话中直接调用 Open Design MCP 工具**，包括：
   - `open-design__create_project` — 创建 OD 项目
   - `open-design__start_run` — 运行一次设计生成
   - `open-design__get_run` — 查看生成状态
   - `open-design__get_artifact` — 拉取生成的文件
   - `open-design__list_files` / `open-design__get_file` — 查看项目文件

## 快速验证

```bash
curl -s od://app/api/skills | jq '.skills | length'
```
