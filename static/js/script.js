const VOICES = {
    openai: [
        { value: 'onyx', text: 'Onyx (Derin Erkek - Önerilen)' },
        { value: 'shimmer', text: 'Shimmer (Sakin Kadın)' },
        { value: 'alloy', text: 'Alloy (Nötr)' },
        { value: 'echo', text: 'Echo (Yankılı)' },
        { value: 'fable', text: 'Fable (İngiliz Aksanı)' },
        { value: 'nova', text: 'Nova (Enerjik)' }
    ],
    edge: [
        { value: 'ahmet', text: 'Ahmet (Türkçe Erkek - Nötr)' },
        { value: 'emel', text: 'Emel (Türkçe Kadın - Sakin)' },
        { value: 'christopher', text: 'Christopher (English Male - Calm)' },
        { value: 'jenny', text: 'Jenny (English Female - Natural)' },
        { value: 'guy', text: 'Guy (English Male - Casual)' }
    ]
};

function updateVoiceOptions() {
    const provider = document.getElementById('providerSelect').value;
    const voiceSelect = document.getElementById('voiceSelect');

    // Clear current options
    voiceSelect.innerHTML = '';

    // Add new options
    VOICES[provider].forEach(v => {
        const option = document.createElement('option');
        option.value = v.value;
        option.innerText = v.text;
        voiceSelect.appendChild(option);
    });
}

// Mode state
let currentMode = 'general';

function switchMode(mode) {
    currentMode = mode;
    // Update Tabs UI
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    if (mode === 'general') document.querySelector('.tabs .tab:nth-child(1)').classList.add('active');
    if (mode === 'book') document.querySelector('.tab.book-tab').classList.add('active');
    if (mode === 'peace') document.querySelector('.tab.peace-tab').classList.add('active');

    // Update Content UI
    document.querySelectorAll('.mode-content').forEach(c => c.classList.remove('active'));
    document.getElementById(`${mode}-mode`).classList.add('active');

    // Logic: Hide voice settings for peace mode
    const voiceCard = document.getElementById('voice-settings');
    const langCard = document.getElementById('lang-settings');
    const durationSelect = document.getElementById('durationSelect');
    
    if (mode === 'peace') {
        if (voiceCard) voiceCard.style.display = 'none';
        if (langCard) langCard.style.display = 'none';
    } else {
        if (voiceCard) voiceCard.style.display = 'block';
        if (langCard) langCard.style.display = 'grid'; // lang-settings is a grid
    }

    // Set default duration for book mode
    if (mode === 'book' && durationSelect) {
        durationSelect.value = '15'; // Default to 15 minutes for book summaries
    } else if (mode === 'general' && durationSelect) {
        durationSelect.value = '30'; // Default to 30 minutes for general videos
    }
}

// Initial Call
document.addEventListener('DOMContentLoaded', updateVoiceOptions);

async function startGeneration() {
    const providerSelect = document.getElementById('providerSelect');
    const voiceSelect = document.getElementById('voiceSelect');
    const voiceSpeed = document.getElementById('voiceSpeed');
    const durationSelect = document.getElementById('durationSelect');
    const languageSelect = document.getElementById('language');
    const subtitleLangSelect = document.getElementById('subtitle_lang');
    const visualStyleSelect = document.getElementById('visualStyle');
    const visualSourceSelect = document.getElementById('visualSource');
    const useCache = document.getElementById('useCache');
    const removeMusic = document.getElementById('removeMusic');
    const btn = document.getElementById('generateBtn');
    const status = document.getElementById('sys-status');
    const terminal = document.getElementById('terminalWindow');

    // Gather inputs based on mode
    let title = "";
    let visualQuery = "";
    let loopType = "";

    if (currentMode === 'general') {
        const titleEl = document.getElementById('videoTitle');
        const visualEl = document.getElementById('visualQuery');
        title = titleEl ? titleEl.value : "";
        visualQuery = visualEl ? visualEl.value : "";
    } else if (currentMode === 'book') {
        const bookEl = document.getElementById('bookTitle');
        title = bookEl ? bookEl.value : "";
    } else if (currentMode === 'peace') {
        const peaceEl = document.getElementById('peaceTopic');
        const loopEl = document.getElementById('loopSelect');
        title = peaceEl ? peaceEl.value : "";
        loopType = loopEl ? loopEl.value : "spiral";
    }

    if (!title.trim()) {
        alert("Lütfen gerekli alanları doldurun (Başlık/Konu eksik)");
        return;
    }

    // UI Updates
    if (document.getElementById('videoTitle')) document.getElementById('videoTitle').disabled = true;
    if (document.getElementById('bookTitle')) document.getElementById('bookTitle').disabled = true;
    if (document.getElementById('peaceTopic')) document.getElementById('peaceTopic').disabled = true;
    visualStyleSelect.disabled = true;
    visualSourceSelect.disabled = true;
    providerSelect.disabled = true;
    voiceSelect.disabled = true;
    voiceSpeed.disabled = true;
    durationSelect.disabled = true;
    languageSelect.disabled = true;
    subtitleLangSelect.disabled = true;
    useCache.disabled = true;
    removeMusic.disabled = true;

    btn.disabled = true;
    btn.innerText = "İŞLENİYOR...";
    status.innerText = "RUNNING";
    status.className = "busy";

    function addLog(msg, type = 'info') {
        const time = new Date().toLocaleTimeString('tr-TR', { hour12: false });
        const logLine = document.createElement('div');
        logLine.className = `log-line ${type}`;
        logLine.innerHTML = `<span class="time">[${time}]</span> <span>${msg}</span>`;
        terminal.appendChild(logLine);
        terminal.scrollTop = terminal.scrollHeight;
    }

    // Clear Terminal except system ready msg if you want, or just append
    terminal.innerHTML = "";

    addLog(`Yeni Görev: "${title}" başlatılıyor...`, 'info');

    if (useCache.checked) {
        addLog("MOD: MEVCUT MATERYAL KULLANILIYOR (Metin/Ses üretimi atlanacak)", 'system');
    }

    addLog(`Ayarlar: Sağlayıcı=${providerSelect.value}, Ses=${voiceSelect.value}, Hız=${voiceSpeed.value}x, Süre=${durationSelect.value}dk, Mod=${currentMode}`, 'system');

    // The following visual theme logging was removed as per the new design snippet.
    // if (visualQuery.trim()) {
    //     terminal.innerHTML += `<div class="log-line system">> Görsel Teması: "${visualQuery}"</div>`;
    // } else if (currentMode === 'book') {
    //     terminal.innerHTML += `<div class="log-line system">> Görsel Teması: Kitap başlığından otomatik oluşturulacak.</div>`;
    // } else if (currentMode === 'peace') {
    //     terminal.innerHTML += `<div class="log-line system">> Görsel Teması: Sakinleştirici döngü (${loopType})</div>`;
    // }


    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title: title,
                visual_query: visualQuery,
                video_mode: currentMode,
                loop_type: loopType,
                provider: providerSelect.value,
                voice: voiceSelect.value,
                speed: parseFloat(voiceSpeed.value),
                duration: parseInt(durationSelect.value),
                language: languageSelect.value,
                subtitle_lang: subtitleLangSelect.value,
                visual_style: visualStyleSelect.value,
                visual_source: visualSourceSelect.value,
                use_cache: useCache.checked,
                remove_music: removeMusic.checked
            })
        });

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split("\n\n");

            lines.forEach(line => {
                if (line.startsWith("data: ")) {
                    try {
                        const data = JSON.parse(line.replace("data: ", ""));

                        if (data.message === "DONE") {
                            addLog("TÜM İŞLEMLER BAŞARIYLA TAMAMLANDI.", 'success');
                        } else if (data.message === "result") {
                            const videoLink = `/output/${data.data}`;
                            const scriptLink = `/output/script.txt`;
                            const seoLink = `/output/seo.txt`;

                            const resultDiv = document.createElement('div');
                            resultDiv.className = 'log-line success result-card';
                            resultDiv.style.flexDirection = 'column';
                            resultDiv.style.alignItems = 'flex-start';
                            resultDiv.style.padding = '20px';
                            resultDiv.style.background = 'rgba(16, 185, 129, 0.1)';
                            resultDiv.style.border = '1px solid var(--accent-success)';
                            resultDiv.style.borderRadius = '15px';
                            resultDiv.style.marginTop = '15px';

                            resultDiv.innerHTML = `
                                <div style="font-weight: bold; font-size: 1.1rem; margin-bottom: 15px;">🚀 ÜRETİM TAMAMLANDI!</div>
                                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                                    <a href="${videoLink}" target="_blank" class="download-link video"><i class="fas fa-video"></i> Videoyu İndir</a>
                                    <a href="${scriptLink}" download="Senaryo.txt" class="download-link script"><i class="fas fa-file-lines"></i> Metin</a>
                                    <a href="${seoLink}" download="SEO.txt" class="download-link seo"><i class="fas fa-chart-line"></i> SEO Paketi</a>
                                </div>
                            `;
                            terminal.appendChild(resultDiv);
                            terminal.scrollTop = terminal.scrollHeight;
                        } else if (data.progress !== undefined) {
                            btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> RENDER: %${data.progress}`;
                        } else if (data.message) {
                            let logType = 'info';
                            if (data.message.includes("HATA") || data.message.includes("KRİTİK")) logType = 'error';
                            if (data.message.includes("BAŞARILI")) logType = 'success';
                            addLog(data.message, logType);
                        }
                    } catch (e) {
                        console.error("JSON parse error:", e, line);
                    }
                }
            });
        }

    } catch (err) {
        terminal.innerHTML += `<div class="log-line error">> KRİTİK HATA: ${err.message}</div>`;
    } finally {
        titleInput.disabled = false;
        visualInput.disabled = false;
        visualStyleSelect.disabled = false;
        visualSourceSelect.disabled = false;
        providerSelect.disabled = false;
        voiceSelect.disabled = false;
        voiceSpeed.disabled = false;
        durationSelect.disabled = false;
        languageSelect.disabled = false;
        useCache.disabled = false;
        removeMusic.disabled = false;
        btn.disabled = false;
        btn.innerText = "OLUŞTUR";
        status.innerText = "READY";
        status.className = "ready";
        terminal.scrollTop = terminal.scrollHeight;
    }
}

async function previewVoice(event) {
    const providerSelect = document.getElementById('providerSelect');
    const voiceSelect = document.getElementById('voiceSelect');
    const voiceSpeed = document.getElementById('voiceSpeed');

    // Simple UI Feedback
    const btn = event.currentTarget;
    const originalText = btn.innerText;
    btn.innerText = "...";
    btn.disabled = true;

    try {
        const response = await fetch('/preview-voice', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                provider: providerSelect.value,
                voice: voiceSelect.value,
                speed: parseFloat(voiceSpeed.value)
            })
        });

        if (!response.ok) throw new Error("Önizleme hatası");

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.play();

    } catch (err) {
        alert("Ses çalınamadı: " + err.message);
    } finally {
        btn.innerText = originalText;
        btn.disabled = false;
    }
}

async function createThumbnail() {
    const titleInput = document.getElementById('thumbTitle');
    const mainTitle = document.getElementById('videoTitle');
    const langEl = document.getElementById('languageSelect') || document.getElementById('language');
    const btn = document.getElementById('thumbBtn');
    const preview = document.getElementById('thumbPreview');
    const img = document.getElementById('thumbImg');
    const link = document.getElementById('thumbLink');

    // Auto-fill from main title if empty
    let titleToUse = titleInput.value.trim();
    if (!titleToUse && mainTitle.value.trim()) {
        titleToUse = mainTitle.value.trim();
        titleInput.value = titleToUse;
    }

    if (!titleToUse) {
        alert("Lütfen bir başlık girin");
        return;
    }

    btn.disabled = true;
    btn.innerText = "ÜRETİLİYOR...";
    preview.style.display = 'none';

    try {
        const response = await fetch('/create-thumbnail', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title: titleToUse,
                language: langEl ? langEl.value : 'tr'
            })
        });

        const data = await response.json();

        if (data.error) throw new Error(data.error);

        // Show result
        // Assuming output server is serving files from /output endpoint? 
        // We might need a route to serve files or use static. 
        // Currently Flask static defaults to /static. 
        // IMPORTANT: We need to serve the output folder. 
        // Let's assume user has direct file access or I'll add a Serve route quickly in next step if needed.
        // Actually, let's fix the route in python first. I'll assume /output/<filename> route exists.

        // Wait, Flask doesn't serve 'output' folder by default.
        // I will add a special route for serving output images in app.py next.

        img.src = '/output/' + data.path;
        link.href = '/output/' + data.path;
        preview.style.display = 'block';

    } catch (err) {
        alert("Hata: " + err.message);
    } finally {
        btn.disabled = false;
        btn.innerText = "GÖRSEL ÜRET";
    }
}
