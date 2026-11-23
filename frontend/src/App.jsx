import { useEffect, useState } from "react";
import "./App.css";
import ReceiptUploader from "./components/ReceiptUploader";

const isStandalone = () =>
    window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;

const isIos = () => /iphone|ipad|ipod/i.test(window.navigator.userAgent);

function InstallButton() {
    const [installEvent, setInstallEvent] = useState(null);
    const [showIosHelp, setShowIosHelp] = useState(false);
    const [installed, setInstalled] = useState(isStandalone);

    useEffect(() => {
        // Chrome/Edge/Android tell us when the app can be installed.
        const onPrompt = (event) => {
            event.preventDefault();
            setInstallEvent(event);
        };
        const onInstalled = () => setInstalled(true);

        window.addEventListener("beforeinstallprompt", onPrompt);
        window.addEventListener("appinstalled", onInstalled);

        return () => {
            window.removeEventListener("beforeinstallprompt", onPrompt);
            window.removeEventListener("appinstalled", onInstalled);
        };
    }, []);

    if (installed) return null;

    async function install() {
        installEvent.prompt();
        await installEvent.userChoice;
        setInstallEvent(null);
    }

    if (installEvent) {
        return (
            <button className="install-button" type="button" onClick={install}>
                Install app
            </button>
        );
    }

    // iPhones can't prompt; they need "Add to Home Screen" from the Share menu.
    if (isIos()) {
        return (
            <div className="install-ios">
                <button className="install-button" type="button" onClick={() => setShowIosHelp((v) => !v)}>
                    Install app
                </button>
                {showIosHelp && (
                    <p className="install-help" role="status">
                        Tap the Share button, then <strong>Add to Home Screen</strong>.
                    </p>
                )}
            </div>
        );
    }

    return null;
}

function App() {
    return (
        <div className="app-shell">
            <header className="topbar">
                <a className="brand" href="/" aria-label="SmartSplit home">
                    <span className="brand-symbol" aria-hidden="true">S</span>
                    <span>SmartSplit</span>
                </a>

                <InstallButton />
            </header>

            <main>
                <ReceiptUploader />
            </main>
        </div>
    );
}

export default App;
