const fs = require("fs");
const path = require("path");
const { spawn, execSync } = require("child_process");

const rootDir = __dirname;
const isWin = process.platform === "win32";

let pythonBin = isWin ? "python" : "python3";
const venvPath = path.join(rootDir, ".venv");
const venvPython = isWin
  ? path.join(venvPath, "Scripts", "python.exe")
  : path.join(venvPath, "bin", "python");
if (fs.existsSync(venvPath)) {
  if (fs.existsSync(venvPython)) {
    pythonBin = venvPython;
  }
}

const envFile = path.join(rootDir, ".env");
const envExample = path.join(rootDir, ".env.example");
if (!fs.existsSync(envFile) && fs.existsSync(envExample)) {
  fs.copyFileSync(envExample, envFile);
}

if (!fs.existsSync(venvPath)) {
  console.log("Setting up Python virtual environment (.venv)...");
  try {
    const sysPy = isWin ? "python" : "python3";
    execSync(`${sysPy} -m venv .venv`, { cwd: rootDir, stdio: "inherit" });
    execSync(`"${venvPython}" -m pip install --upgrade pip`, { cwd: rootDir, stdio: "inherit" });
    if (fs.existsSync(venvPython)) {
      pythonBin = venvPython;
    }
  } catch (err) {
    console.error("Virtual environment setup error:", err.message);
  }
}

if (fs.existsSync(venvPython)) {
  pythonBin = venvPython;
  try {
    execSync(`"${venvPython}" -m pip install -r backend/requirements.txt`, { cwd: rootDir, stdio: "inherit" });
  } catch (err) {
    console.error("Backend dependency installation error:", err.message);
    process.exit(1);
  }
}

const nodeModulesPath = path.join(rootDir, "frontend", "node_modules");
if (!fs.existsSync(nodeModulesPath)) {
  console.log("Installing frontend packages...");
  try {
    const npmCmd = isWin ? "npm.cmd" : "npm";
    execSync(`${npmCmd} install`, { cwd: path.join(rootDir, "frontend"), stdio: "inherit" });
  } catch (err) {
    console.error("Frontend package installation error:", err.message);
  }
}

console.log("==================================================================");
console.log(" Enhanced NIDS - Starting Complete System via node dev.js         ");
console.log("==================================================================");
console.log(`Python: ${pythonBin}`);
console.log("Backend:  http://localhost:8080");
console.log("Frontend: http://localhost:3000");

const backendProcess = spawn(
  pythonBin,
  ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8080"],
  {
    cwd: rootDir,
    stdio: "inherit",
    env: { ...process.env, PYTHONPATH: rootDir },
  }
);

const npmCmd = isWin ? "npm.cmd" : "npm";
const frontendCommand = isWin ? (process.env.ComSpec || "cmd.exe") : npmCmd;
const frontendArgs = isWin ? ["/d", "/s", "/c", `${npmCmd} run dev`] : ["run", "dev"];
const frontendProcess = spawn(
  frontendCommand,
  frontendArgs,
  {
    cwd: path.join(rootDir, "frontend"),
    stdio: "inherit",
    env: process.env,
  }
);

let isShuttingDown = false;
function shutdown() {
  if (isShuttingDown) return;
  isShuttingDown = true;
  console.log("\nStopping Enhanced NIDS services...");
  try {
    if (backendProcess && !backendProcess.killed) {
      if (isWin) {
        execSync(`taskkill /pid ${backendProcess.pid} /T /F 2>nul`);
      } else {
        backendProcess.kill("SIGTERM");
      }
    }
  } catch {}
  try {
    if (frontendProcess && !frontendProcess.killed) {
      if (isWin) {
        execSync(`taskkill /pid ${frontendProcess.pid} /T /F 2>nul`);
      } else {
        frontendProcess.kill("SIGTERM");
      }
    }
  } catch {}
  process.exit(0);
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
process.on("exit", shutdown);

async function openBrowserWhenBackendIsReady() {
  for (let attempt = 0; attempt < 120 && !isShuttingDown; attempt += 1) {
    if (backendProcess.exitCode !== null) {
      console.error("Backend exited before becoming ready; browser was not opened.");
      return;
    }

    try {
      const response = await fetch("http://127.0.0.1:8080/api/v1/health", {
        signal: AbortSignal.timeout(2000),
      });
      if (response.ok) {
        setTimeout(openBrowser, 3000);
        return;
      }
    } catch {
      // The backend may still be starting.
    }

    await new Promise((resolve) => setTimeout(resolve, 1000));
  }

  if (!isShuttingDown) {
    console.error("Backend did not become ready; browser was not opened.");
  }
}

function openBrowser() {
  if (isShuttingDown) return;
  const targetUrl = "http://localhost:3000";
  if (isWin) {
    spawn("cmd", ["/c", "start", targetUrl], { detached: true, stdio: "ignore" });
  } else if (process.platform === "darwin") {
    spawn("open", [targetUrl], { detached: true, stdio: "ignore" });
  } else {
    spawn("xdg-open", [targetUrl], { detached: true, stdio: "ignore" });
  }
}

openBrowserWhenBackendIsReady();

