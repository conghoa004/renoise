/* RENOISE Studio Frontend Controller (Upload, Mic Record, Polling, A/B Waveform Player) */

(function () {
  const dropZone = document.getElementById('drop-zone');
  const fileInput = document.getElementById('audio-file-input');
  const selectedFileBox = document.getElementById('selected-file-box');
  const selectedFileName = document.getElementById('selected-file-name');
  const selectedFileMeta = document.getElementById('selected-file-meta');
  const clearFileBtn = document.getElementById('clear-file-btn');

  const recordBtn = document.getElementById('record-btn');
  const recordBtnIcon = document.getElementById('record-btn-icon');
  const recordBtnLabel = document.getElementById('record-btn-label');
  const micDot = document.getElementById('mic-dot');
  const micStatusText = document.getElementById('mic-status-text');

  const strengthSlider = document.getElementById('strength-slider');
  const strengthValue = document.getElementById('strength-value');
  const autoFallbackCheckbox = document.getElementById('auto-fallback-checkbox');

  const form = document.getElementById('denoise-form');
  const submitBtn = document.getElementById('submit-btn');
  const submitIdleIcon = document.getElementById('submit-idle-icon');
  const submitSpinner = document.getElementById('submit-spinner');
  const submitBtnText = document.getElementById('submit-btn-text');
  const statusBanner = document.getElementById('status-banner');

  const abBtnBefore = document.getElementById('ab-btn-before');
  const abBtnAfter = document.getElementById('ab-btn-after');
  const playPauseBtn = document.getElementById('play-pause-btn');
  const iconPlay = document.getElementById('icon-play');
  const iconPause = document.getElementById('icon-pause');
  const timeCurrentEl = document.getElementById('time-current');
  const timeTotalEl = document.getElementById('time-total');
  const activeTrackLabel = document.getElementById('active-track-label');
  const activeJobSubtitle = document.getElementById('active-job-subtitle');
  const downloadBtn = document.getElementById('download-clean-btn');

  const canvasBefore = document.getElementById('waveform-before');
  const canvasAfter = document.getElementById('waveform-after');
  const metaBeforeBadge = document.getElementById('meta-before-badge');
  const metaAfterBadge = document.getElementById('meta-after-badge');

  const statModel = document.getElementById('stat-model');
  const statSamplerate = document.getElementById('stat-samplerate');
  const statDuration = document.getElementById('stat-duration');
  const statElapsed = document.getElementById('stat-elapsed');

  const recentJobsList = document.getElementById('recent-jobs-list');
  const audioBefore = document.getElementById('audio-before');
  const audioAfter = document.getElementById('audio-after');

  let chosenFile = null;
  let activeJob = null;
  let activeChannel = 'after'; // 'before' | 'after'
  let isPlaying = false;
  let rafId = null;

  let mediaRecorder = null;
  let recordedChunks = [];
  let recordTimer = null;
  let recordSeconds = 0;

  // ---------- Helpers ----------
  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatBytes(bytes) {
    if (!bytes) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB'];
    let i = 0;
    let val = bytes;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
  }

  function formatTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return '00:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  function showStatus(message, tone = 'info') {
    statusBanner.classList.remove(
      'hidden',
      'border-emerald-500/30', 'bg-emerald-500/10', 'text-emerald-200',
      'border-rose-500/30', 'bg-rose-500/10', 'text-rose-200',
      'border-cyan-500/30', 'bg-cyan-500/10', 'text-cyan-200'
    );
    if (tone === 'success') {
      statusBanner.classList.add('border-emerald-500/30', 'bg-emerald-500/10', 'text-emerald-200');
    } else if (tone === 'error') {
      statusBanner.classList.add('border-rose-500/30', 'bg-rose-500/10', 'text-rose-200');
    } else {
      statusBanner.classList.add('border-cyan-500/30', 'bg-cyan-500/10', 'text-cyan-200');
    }
    statusBanner.textContent = message;
  }

  function setSelectedFile(file) {
    chosenFile = file;
    if (!file) {
      selectedFileBox.classList.add('hidden');
      selectedFileBox.classList.remove('flex');
      fileInput.value = '';
      return;
    }
    selectedFileName.textContent = file.name;
    selectedFileMeta.textContent = `${formatBytes(file.size)} • Sẵn sàng xử lý`;
    selectedFileBox.classList.remove('hidden');
    selectedFileBox.classList.add('flex');
  }

  // ---------- Drag & Drop / File Picker ----------
  dropZone.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  });

  ['dragenter', 'dragover'].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.add('border-emerald-400', 'bg-slate-900');
    });
  });

  ['dragleave', 'drop'].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.remove('border-emerald-400', 'bg-slate-900');
    });
  });

  dropZone.addEventListener('drop', (e) => {
    const files = e.dataTransfer?.files;
    if (files && files[0]) {
      setSelectedFile(files[0]);
    }
  });

  clearFileBtn.addEventListener('click', () => setSelectedFile(null));

  strengthSlider.addEventListener('input', () => {
    strengthValue.textContent = `${Math.round(parseFloat(strengthSlider.value) * 100)}%`;
  });

  // ---------- Browser Mic Recorder ----------
  recordBtn.addEventListener('click', async () => {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
      mediaRecorder.stop();
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showStatus('Trình duyệt không hỗ trợ ghi âm trực tiếp.', 'error');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recordedChunks = [];
      mediaRecorder = new MediaRecorder(stream);

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) recordedChunks.push(e.data);
      };

      mediaRecorder.onstop = () => {
        clearInterval(recordTimer);
        stream.getTracks().forEach((t) => t.stop());
        micDot.classList.remove('bg-rose-500', 'animate-ping');
        micDot.classList.add('bg-emerald-400');
        recordBtnIcon.classList.remove('fa-stop', 'text-rose-400');
        recordBtnIcon.classList.add('fa-microphone');
        recordBtnLabel.textContent = 'Ghi âm';
        micStatusText.textContent = `Đã thu ${recordSeconds}s — sẵn sàng khử nhiễu`;

        const blob = new Blob(recordedChunks, { type: 'audio/webm' });
        const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
        const recordedFile = new File([blob], `mic_record_${stamp}.webm`, { type: 'audio/webm' });
        setSelectedFile(recordedFile);
      };

      mediaRecorder.start();
      recordSeconds = 0;
      micDot.classList.remove('bg-slate-600', 'bg-emerald-400');
      micDot.classList.add('bg-rose-500', 'animate-ping');
      recordBtnIcon.classList.remove('fa-microphone');
      recordBtnIcon.classList.add('fa-stop', 'text-rose-400');
      recordBtnLabel.textContent = 'Dừng thu';
      micStatusText.textContent = 'Đang thu âm... 00:00';
      recordTimer = setInterval(() => {
        recordSeconds += 1;
        micStatusText.textContent = `Đang thu âm... ${formatTime(recordSeconds)}`;
      }, 1000);
    } catch (err) {
      showStatus('Không thể truy cập micro. Hãy cấp quyền micro cho trình duyệt.', 'error');
    }
  });

  // ---------- Waveform Rendering ----------
  function drawWaveform(canvas, peaks, progressRatio, colors) {
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.clientWidth || 500;
    const height = canvas.clientHeight || 72;

    if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
    }

    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);

    if (!peaks || peaks.length === 0) {
      ctx.fillStyle = '#334155';
      ctx.fillRect(0, height / 2 - 1, width, 2);
      ctx.restore();
      return;
    }

    const barCount = peaks.length;
    const step = width / barCount;
    const barWidth = Math.max(1.5, step * 0.62);
    const midY = height / 2;

    for (let i = 0; i < barCount; i++) {
      const amp = Math.max(0.06, peaks[i]);
      const barH = amp * (height - 12);
      const x = i * step + (step - barWidth) / 2;
      const y = midY - barH / 2;
      const ratio = i / barCount;

      ctx.fillStyle = ratio <= progressRatio ? colors.played : colors.unplayed;
      ctx.beginPath();
      ctx.roundRect(x, y, barWidth, barH, 2);
      ctx.fill();
    }

    if (progressRatio > 0 && progressRatio < 1) {
      const playX = progressRatio * width;
      ctx.fillStyle = colors.cursor;
      ctx.fillRect(playX - 1, 2, 2, height - 4);
    }

    ctx.restore();
  }

  function renderBothWaveforms() {
    const activeAudio = activeChannel === 'before' ? audioBefore : audioAfter;
    const duration = activeAudio.duration || activeJob?.output_meta?.duration_sec || activeJob?.input_meta?.duration_sec || 0;
    const ratio = duration > 0 ? Math.min(1, Math.max(0, activeAudio.currentTime / duration)) : 0;

    timeCurrentEl.textContent = formatTime(activeAudio.currentTime);
    timeTotalEl.textContent = formatTime(duration);

    drawWaveform(canvasBefore, activeJob?.waveform_before || [], activeChannel === 'before' ? ratio : 0, {
      played: '#F59E0B',
      unplayed: activeChannel === 'before' ? '#78350F' : '#334155',
      cursor: '#FDE68A',
    });

    drawWaveform(canvasAfter, activeJob?.waveform_after || [], activeChannel === 'after' ? ratio : 0, {
      played: '#10B981',
      unplayed: activeChannel === 'after' ? '#065F46' : '#334155',
      cursor: '#A7F3D0',
    });
  }

  function tickPlayback() {
    renderBothWaveforms();
    if (isPlaying) {
      rafId = requestAnimationFrame(tickPlayback);
    }
  }

  function updateABButtons() {
    const activeBeforeCls = ['bg-amber-500/20', 'text-amber-300', 'border', 'border-amber-500/40'];
    const activeAfterCls = ['bg-emerald-500/20', 'text-emerald-300', 'border', 'border-emerald-500/40'];
    const idleCls = ['text-slate-400'];

    abBtnBefore.classList.remove(...activeBeforeCls, ...idleCls);
    abBtnAfter.classList.remove(...activeAfterCls, ...idleCls);

    if (activeChannel === 'before') {
      abBtnBefore.classList.add(...activeBeforeCls);
      abBtnAfter.classList.add(...idleCls);
      activeTrackLabel.textContent = 'Đang phát: Âm thanh gốc (Trước khử nhiễu)';
    } else {
      abBtnAfter.classList.add(...activeAfterCls);
      abBtnBefore.classList.add(...idleCls);
      activeTrackLabel.textContent = 'Đang phát: Âm thanh sạch (Sau khử nhiễu)';
    }
  }

  function setPlayingState(playing) {
    isPlaying = playing;
    iconPlay.classList.toggle('hidden', playing);
    iconPause.classList.toggle('hidden', !playing);
    if (playing) {
      rafId = requestAnimationFrame(tickPlayback);
    } else if (rafId) {
      cancelAnimationFrame(rafId);
      renderBothWaveforms();
    }
  }

  async function switchChannel(target) {
    if (!activeJob || activeJob.status !== 'completed') return;
    if (target === activeChannel) return;

    const prevAudio = activeChannel === 'before' ? audioBefore : audioAfter;
    const nextAudio = target === 'before' ? audioBefore : audioAfter;
    const currentT = prevAudio.currentTime || 0;
    const wasPlaying = !prevAudio.paused;

    prevAudio.pause();
    activeChannel = target;
    updateABButtons();

    if (Number.isFinite(nextAudio.duration) && currentT < nextAudio.duration) {
      nextAudio.currentTime = currentT;
    }
    if (wasPlaying) {
      await nextAudio.play();
      setPlayingState(true);
    } else {
      renderBothWaveforms();
    }
  }

  abBtnBefore.addEventListener('click', () => switchChannel('before'));
  abBtnAfter.addEventListener('click', () => switchChannel('after'));

  playPauseBtn.addEventListener('click', async () => {
    if (!activeJob || activeJob.status !== 'completed') return;
    const currentAudio = activeChannel === 'before' ? audioBefore : audioAfter;
    if (currentAudio.paused) {
      await currentAudio.play();
      setPlayingState(true);
    } else {
      currentAudio.pause();
      setPlayingState(false);
    }
  });

  [audioBefore, audioAfter].forEach((el) => {
    el.addEventListener('ended', () => setPlayingState(false));
    el.addEventListener('loadedmetadata', renderBothWaveforms);
  });

  function bindSeek(canvas, targetChannel) {
    canvas.addEventListener('click', async (e) => {
      if (!activeJob || activeJob.status !== 'completed') return;
      if (activeChannel !== targetChannel) {
        await switchChannel(targetChannel);
      }
      const rect = canvas.getBoundingClientRect();
      const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
      const audioEl = targetChannel === 'before' ? audioBefore : audioAfter;
      if (Number.isFinite(audioEl.duration) && audioEl.duration > 0) {
        audioEl.currentTime = ratio * audioEl.duration;
        renderBothWaveforms();
      }
    });
  }

  bindSeek(canvasBefore, 'before');
  bindSeek(canvasAfter, 'after');

  // ---------- Load Job into Comparator ----------
  function loadJobIntoStudio(job) {
    activeJob = job;
    audioBefore.pause();
    audioAfter.pause();
    setPlayingState(false);

    activeJobSubtitle.textContent = `File: ${job.original_filename} (ID: ${job.id})`;
    statModel.textContent = job.model_used || job.requested_model || '--';
    statSamplerate.textContent = job.output_meta
      ? `${job.output_meta.sample_rate.toLocaleString()} Hz`
      : job.input_meta
      ? `${job.input_meta.sample_rate.toLocaleString()} Hz`
      : '--';
    statDuration.textContent = job.output_meta
      ? `${job.output_meta.duration_sec}s`
      : job.input_meta
      ? `${job.input_meta.duration_sec}s`
      : '--';
    statElapsed.textContent = job.processing_time_sec ? `${job.processing_time_sec}s` : '--';

    metaBeforeBadge.textContent = job.input_meta
      ? `${job.input_meta.sample_rate} Hz • RMS ${job.input_meta.rms_db} dB`
      : '--';
    metaAfterBadge.textContent = job.output_meta
      ? `${job.output_meta.sample_rate} Hz • RMS ${job.output_meta.rms_db} dB`
      : '--';

    if (job.status === 'completed') {
      audioBefore.src = `/api/audio/input/${job.id}`;
      audioAfter.src = `/api/audio/output/${job.id}`;
      activeChannel = 'after';
      abBtnBefore.disabled = false;
      abBtnAfter.disabled = false;
      playPauseBtn.disabled = false;
      downloadBtn.href = `/api/download/${job.id}`;
      downloadBtn.classList.remove('pointer-events-none', 'opacity-50');
      updateABButtons();
      renderBothWaveforms();
    } else {
      abBtnBefore.disabled = true;
      abBtnAfter.disabled = true;
      playPauseBtn.disabled = true;
      downloadBtn.classList.add('pointer-events-none', 'opacity-50');
      renderBothWaveforms();
    }
  }

  // ---------- Recent Jobs List Refresh ----------
  async function refreshRecentJobs() {
    const res = await fetch('/api/jobs?limit=5');
    if (!res.ok) return;
    const jobs = await res.json();
    if (!jobs.length) return;

    recentJobsList.innerHTML = jobs
      .map((job) => {
        const badge =
          job.status === 'completed'
            ? '<span class="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">Hoàn tất</span>'
            : job.status === 'failed'
            ? '<span class="rounded bg-rose-500/15 px-1.5 py-0.5 font-mono text-[10px] text-rose-300">Lỗi</span>'
            : '<span class="rounded bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">Đang chạy</span>';

        const elapsed = job.processing_time_sec ? ` • ${job.processing_time_sec}s` : '';
        const safeName = escapeHtml(job.original_filename);
        const safeModel = escapeHtml(job.model_used || job.requested_model);
        const safeId = escapeHtml(job.id);
        return `
          <div data-job-id="${safeId}" class="job-row flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 px-3.5 py-2.5 transition hover:border-slate-600">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <p class="truncate text-sm font-semibold text-slate-200">${safeName}</p>
                ${badge}
              </div>
              <p class="mt-0.5 font-mono text-[11px] text-slate-400">${safeModel}${elapsed}</p>
            </div>
            <button type="button" class="load-job-btn shrink-0 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-semibold text-slate-200 hover:border-emerald-500/50 hover:text-emerald-300">
              Mở A/B
            </button>
          </div>
        `;
      })
      .join('');

    bindRecentJobClicks(jobs);
  }

  function bindRecentJobClicks(jobsList) {
    recentJobsList.querySelectorAll('.job-row').forEach((row) => {
      row.addEventListener('click', () => {
        const id = row.getAttribute('data-job-id');
        const found = jobsList.find((j) => j.id === id);
        if (found) loadJobIntoStudio(found);
      });
    });
  }

  // ---------- Form Submit & Polling ----------
  async function pollJobUntilDone(jobId) {
    while (true) {
      await new Promise((r) => setTimeout(r, 750));
      const res = await fetch(`/api/jobs/${jobId}`);
      if (!res.ok) throw new Error('Không thể kiểm tra tiến trình xử lý.');
      const job = await res.json();

      if (job.status === 'completed') {
        showStatus(
          `Hoàn tất khử nhiễu bằng ${job.model_used} trong ${job.processing_time_sec}s!`,
          'success'
        );
        loadJobIntoStudio(job);
        await refreshRecentJobs();
        return;
      }
      if (job.status === 'failed') {
        showStatus(job.error_message || 'Xử lý âm thanh thất bại.', 'error');
        await refreshRecentJobs();
        return;
      }
      showStatus(job.status_message || 'Đang xử lý âm thanh...', 'info');
    }
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!chosenFile) {
      showStatus('Vui lòng chọn file âm thanh hoặc thu âm từ micro trước.', 'error');
      return;
    }

    const selectedModel = form.querySelector('input[name="model_name"]:checked')?.value;
    const formData = new FormData();
    formData.append('file', chosenFile);
    formData.append('model_name', selectedModel || 'MossFormer2_SE_48K');
    formData.append('strength', strengthSlider.value);
    formData.append('auto_fallback', autoFallbackCheckbox.checked ? 'true' : 'false');

    submitBtn.disabled = true;
    submitIdleIcon.classList.add('hidden');
    submitSpinner.classList.remove('hidden');
    submitBtnText.textContent = 'Đang tải lên & xử lý...';
    showStatus('Đang gửi âm thanh lên máy chủ...', 'info');

    try {
      const res = await fetch('/api/denoise', { method: 'POST', body: formData });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Gửi yêu cầu khử nhiễu thất bại.');
      }
      await pollJobUntilDone(data.id);
    } catch (err) {
      showStatus(err.message || 'Đã xảy ra lỗi không mong muốn.', 'error');
    } finally {
      submitBtn.disabled = false;
      submitIdleIcon.classList.remove('hidden');
      submitSpinner.classList.add('hidden');
      submitBtnText.textContent = 'Bắt Đầu Khử Nhiễu';
    }
  });

  // ---------- Init ----------
  const initialJobs = Array.isArray(window.__INITIAL_JOBS__) ? window.__INITIAL_JOBS__ : [];
  bindRecentJobClicks(initialJobs);
  const firstCompleted = initialJobs.find((j) => j.status === 'completed');
  if (firstCompleted) {
    loadJobIntoStudio(firstCompleted);
  } else {
    renderBothWaveforms();
  }

  window.addEventListener('resize', renderBothWaveforms);
})();
