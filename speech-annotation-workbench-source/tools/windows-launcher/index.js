#!/usr/bin/env node

const fs = require("fs");
const path = require("path");
const { spawnSync } = require("child_process");

function isWindows() {
  return process.platform === "win32" || process.env.OS === "Windows_NT";
}

function isLinux() {
  return process.platform === "linux";
}

function fail(message, details = "") {
  const text = details ? `${message}\n\n${details}` : message;
  console.error(text);
  process.exit(1);
}

function isWorkbenchRoot(candidate) {
  if (!candidate || !fs.existsSync(candidate)) return false;

  const startScript = path.join(candidate, "start-workbench.ps1");
  const composeFile = path.join(candidate, "docker-compose.yml");
  return fs.existsSync(startScript) && fs.existsSync(composeFile);
}

function collectChildDirs(parentDir) {
  if (!parentDir || !fs.existsSync(parentDir)) return [];

  try {
    return fs
      .readdirSync(parentDir, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => path.join(parentDir, entry.name));
  } catch {
    return [];
  }
}

function findRepoRoot() {
  const execDir = path.dirname(process.execPath);
  const scriptDir = __dirname;
  const baseCandidates = [
    execDir,
    path.resolve(execDir, ".."),
    scriptDir,
    path.resolve(scriptDir, "..", ".."),
  ];
  const childCandidates = baseCandidates.flatMap((candidate) => collectChildDirs(candidate));
  const candidates = [...new Set([...baseCandidates, ...childCandidates])];

  for (const candidate of candidates) {
    if (isWorkbenchRoot(candidate)) {
      return candidate;
    }
  }

  fail(
    "未找到语音标注工具目录。",
    "请将启动器与源码根目录放在同一目录下，或直接放在源码根目录中。"
  );
}

function findPowerShell() {
  const candidates = [
    "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
    "powershell.exe",
  ];
  for (const candidate of candidates) {
    if (candidate.includes("\\") && !fs.existsSync(candidate)) continue;
    return candidate;
  }
  fail("未找到 PowerShell。请确认当前系统为 Windows，并已安装 PowerShell。");
}

function findShell() {
  const candidates = ["/bin/bash", "/usr/bin/bash", "bash"];
  for (const candidate of candidates) {
    if (candidate.includes("/") && !fs.existsSync(candidate)) continue;
    return candidate;
  }
  fail("未找到 bash。请确认当前系统为 Linux，并已安装 bash。");
}

function main() {
  if (!isWindows() && !isLinux()) {
    fail("当前启动器仅支持 Windows 和 Linux。");
  }

  const repoRoot = findRepoRoot();
  let result;

  if (isWindows()) {
    const scriptPath = path.join(repoRoot, "start-workbench.ps1");
    const powerShell = findPowerShell();
    result = spawnSync(
      powerShell,
      ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", scriptPath],
      {
        cwd: repoRoot,
        stdio: "inherit",
        windowsHide: false,
      }
    );
  } else {
    const scriptPath = path.join(repoRoot, "scripts", "start.sh");
    if (!fs.existsSync(scriptPath)) {
      fail("未找到 Linux 启动脚本。", `缺少文件: ${scriptPath}`);
    }
    const shell = findShell();
    result = spawnSync(shell, [scriptPath], {
      cwd: repoRoot,
      stdio: "inherit",
    });
  }

  if (result.error) {
    fail("启动失败。", String(result.error));
  }

  process.exit(result.status ?? 0);
}

main();
