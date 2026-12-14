// Ссылка на сообщение Slack (<workspace>.slack.com/archives/…) во вкладке:
// Slack показывает «Launching …» и зовёт десктопное приложение через slack://,
// а его нет — Slack у нас PWA, и портал отвечает «No Apps available». Запуск
// PWA с URL открыл бы второе окно (launch_handler у Slack такой), поэтому
// отдаём путь в background, а тот ведёт по нему уже открытое окно Slack.
// Окна Slack нет — ничего не трогаем, страница идёт своим путём.

const m = location.pathname.match(/^\/archives\/([A-Z0-9]+)(?:\/p(\d{10})(\d{6}))?/);
if (m && location.hostname !== 'app.slack.com') {
    const [, channel, sec, usec] = m;
    const threadTs = new URLSearchParams(location.search).get('thread_ts')
        ?? (sec ? `${sec}.${usec}` : null);
    chrome.runtime.sendMessage({ slack: { channel, threadTs } });
}
