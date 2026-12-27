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

const FRONTEND_PATH = path.join(
    PROJECT_ROOT,
    "frontend",
    "index.html"
);

const BACKEND_PATH = path.join(
    PROJECT_ROOT,
    "backend",
    "app.py"
);

const PYTHON_PATH = path.join(
    PROJECT_ROOT,
    "venv",
    "bin",
    "python"
);


// =====================================
// CHECK REQUIRED FILES
// =====================================

function checkFiles() {

    const requiredFiles = [
        FRONTEND_PATH,
        BACKEND_PATH,
        PYTHON_PATH
    ];

    for (const file of requiredFiles) {

        if (!fs.existsSync(file)) {

            throw new Error(
                `Required file not found:\n${file}`
            );
        }
    }
}


// =====================================
// CHECK BACKEND CONNECTION
// =====================================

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

        socket.connect(
            BACKEND_PORT,
            BACKEND_HOST,
            () => finish(true)
        );

        socket.on("error", () => finish(false));

        socket.on("timeout", () => finish(false));

    });
}


// =====================================
// START BACKEND
// =====================================

async function startBackend() {

    checkFiles();

    const alreadyRunning = await checkBackend();

    if (alreadyRunning) {

        console.log("Backend port is already active.");

        return true;
    }

    console.log("Starting AutoPilot backend...");

    backendProcess = spawn(
        PYTHON_PATH,
        [BACKEND_PATH],
        {
            cwd: path.join(PROJECT_ROOT, "backend"),

            stdio: "inherit",

            env: {
                ...process.env,
                PYTHONUNBUFFERED: "1"
            }
        }
    );

    let startupError = null;
    let backendExited = false;

    backendProcess.on("error", (error) => {

        startupError = error;

        console.error(
            "Backend startup error:",
            error
        );

    });

    backendProcess.on("exit", (code) => {

        backendExited = true;

        console.log(
            "Backend exited:",
            code
        );

        backendProcess = null;

    });


    // WAIT FOR FLASK SERVER

    for (let i = 0; i < 30; i++) {

        await new Promise(resolve =>
            setTimeout(resolve, 500)
        );

        if (startupError) {
            throw startupError;
        }

        if (backendExited) {

            throw new Error(
                "Backend process exited before startup."
            );
        }

        if (await checkBackend()) {

            console.log(
                "Backend connected successfully."
            );

            return true;
        }

    }

    throw new Error(
        "Flask backend did not start within 15 seconds."
    );
}


// =====================================
// CREATE WINDOW
// =====================================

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

    mainWindow.webContents.on(
        "did-fail-load",
        (event, errorCode, errorDescription) => {

            console.error(
                "Frontend loading failed:",
                errorCode,
                errorDescription
            );

        }
    );

    mainWindow.on("closed", () => {

        mainWindow = null;

    });

}


// =====================================
// APPLICATION READY
// =====================================

app.whenReady().then(async () => {

    try {

        await startBackend();

        createWindow();

    }

    catch (error) {

        console.error(error);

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


// =====================================
// CLOSE APPLICATION
// =====================================

app.on("before-quit", () => {

    if (
        backendProcess &&
        backendProcess.exitCode === null
    ) {

        backendProcess.kill("SIGTERM");

        backendProcess = null;

    }

});


// =====================================
// MACOS WINDOW BEHAVIOUR
// =====================================

app.on("window-all-closed", () => {

    if (process.platform !== "darwin") {

        app.quit();

    }

});