// URL от content.js — в native host, тот запускает browser-here. Хост не
// поставлен, упал или не нашёл browser-here — открываем ссылку как открыл бы
// Chrome: пусть не на том столе, но не потерять.
const openHere = (url) => {
    chrome.runtime.sendNativeMessage('dev.tihonove.browser_here', { url }, (reply) => {
        if (chrome.runtime.lastError || !reply?.ok) {
            console.warn('browser-here:', chrome.runtime.lastError?.message ?? reply);
            chrome.tabs.create({ url });
        }
    });
};

// Ссылка на сообщение от slack.js — в уже открытое окно Slack (PWA): перейти,
// поднять окно, закрыть вкладку «Launching …». Team ID берём из адреса
// самого окна (/client/T…/…), в ссылке /archives/ его нет.
const openInSlackApp = async ({ channel, threadTs }, fromTab) => {
    const tabs = await chrome.tabs.query({ url: 'https://app.slack.com/client/*' });
    const wins = await Promise.all(tabs.map((t) => chrome.windows.get(t.windowId)));
    const tab = tabs.find((t, i) => wins[i].type === 'app');
    const team = tab?.url.match(/\/client\/([A-Z0-9]+)/)?.[1];
    if (!team) return;

    let path = `/client/${team}/${channel}`;
    if (threadTs) path += `/thread/${channel}-${threadTs}`;
    // Сначала без перезагрузки: content.js в окне Slack меняет адрес через
    // history и будит роутер Slack событием popstate. Не ответил (скрипта в
    // окне нет — открыто до установки расширения) — полный переход.
    try {
        const r = await chrome.tabs.sendMessage(tab.id, { slackNavigate: path });
        if (!r?.ok) throw new Error('no reply');
    } catch {
        await chrome.tabs.update(tab.id, { url: `https://app.slack.com${path}` });
    }
    await chrome.windows.update(tab.windowId, { focused: true });
    if (fromTab) chrome.tabs.remove(fromTab.id);
};

chrome.runtime.onMessage.addListener((msg, sender) => {
    if (msg.slack) openInSlackApp(msg.slack, sender.tab);
    else if (msg.url) openHere(msg.url);
});
