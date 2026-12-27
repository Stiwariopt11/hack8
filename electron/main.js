const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const net = require("net");
const fs = require("fs");

let mainWindow = null;
let backendProcess = null;

const BACKEND_HOST = "127.0.0.1";
const BACKEND_PORT = 5009;

const PROJECT_ROOT = path.join(__dirname, "..");

const FRONTEND_PATH = app.isPackaged
    ? path.join(process.resourcesPath, "frontend", "index.html")
    : path.join(PROJECT_ROOT, "frontend", "index.html");

const BACKEND_PATH = app.isPackaged
    ? path.join(
        process.resourcesPath,
        "backend",
        "autopilot-backend",
        process.platform === "win32"
            ? "autopilot-backend.exe"
            : "autopilot-backend"
      )
    : path.join(PROJECT_ROOT, "backend", "app.py");

const PYTHON_PATH = path.join(
    PROJECT_ROOT,
    "venv",
    "bin",
    "python"
);

const RECORDINGS_DIR = path.join(
    app.getPath("userData"),
    "recordings"
);

function checkFiles() {

    const requiredFiles = [
        FRONTEND_PATH,
        BACKEND_PATH
    ];

    if (!app.isPackaged) {
        requiredFiles.push(PYTHON_PATH);
    }

    for (const file of requiredFiles) {
        if (!fs.existsSync(file)) {
            throw new Error(`Required file not found:\n${file}`);
        }
    }

    fs.mkdirSync(RECORDINGS_DIR, { recursive: true });
}

function checkBackend() {

    return new Promise((resolve) => {

        const socket = new net.Socket();
        let finished = false;

        function finish(result) {
            if (finished) return;
            finished = true;
            socket.destroy();
            resolve(result);
        }

        socket.setTimeout(1000);

        socket.connect(BACKEND_PORT, BACKEND_HOST, () => {
            finish(true);
        });

        socket.on("error", () => finish(false));
        socket.on("timeout", () => finish(false));
    });
}

async function startBackend() {

    checkFiles();

    if (await checkBackend()) {
        console.log("Backend already running.");
        return;
    }

    const executable = app.isPackaged
        ? BACKEND_PATH
        : PYTHON_PATH;

    const args = app.isPackaged
        ? []
        : [BACKEND_PATH];

    backendProcess = spawn(executable, args, {

        cwd: app.isPackaged
            ? path.dirname(BACKEND_PATH)
            : path.join(PROJECT_ROOT, "backend"),

        stdio: "inherit",

        env: {
            ...process.env,
            PYTHONUNBUFFERED: "1",
            AUTOPILOT_RECORDINGS_DIR: RECORDINGS_DIR
        }
    });

    backendProcess.on("error", (error) => {
        console.error("Backend error:", error);
    });

    for (let i = 0; i < 30; i++) {

        await new Promise(resolve => setTimeout(resolve, 500));

        if (backendProcess.exitCode !== null) {
            throw new Error("Backend stopped unexpectedly.");
        }

        if (await checkBackend()) {
            console.log("Backend connected.");
            return;
        }
    }

    throw new Error("Backend failed to start.");
}

function createWindow() {

    mainWindow = new BrowserWindow({

        width: 1100,
        height: 750,
        minWidth: 850,
        minHeight: 600,
        title: "AutoPilot",
        backgroundColor: "#101116",
        show: false,

        webPreferences: {
            nodeIntegration: false,
            contextIsolation: true,
            sandbox: true
        }
    });

    mainWindow.loadFile(FRONTEND_PATH);

    mainWindow.once("ready-to-show", () => {
        mainWindow.show();
    });

    mainWindow.on("closed", () => {
        mainWindow = null;
    });
}

app.whenReady().then(async () => {

    try {
        await startBackend();
        createWindow();

    } catch (error) {

        dialog.showErrorBox(
            "AutoPilot Startup Error",
            error.message
        );

        app.quit();
        return;
    }

    app.on("activate", () => {
        if (BrowserWindow.getAllWindows().length === 0) {
            createWindow();
        }
    });
});

app.on("before-quit", () => {

    if (backendProcess && backendProcess.exitCode === null) {
        backendProcess.kill("SIGTERM");
    }
});

app.on("window-all-closed", () => {

    if (process.platform !== "darwin") {
        app.quit();
    }
});