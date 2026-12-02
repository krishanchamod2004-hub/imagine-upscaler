(() => {
  // 1. Mobile Navigation
  const mobileToggle = document.getElementById('mobileToggle');
  const navLinks = document.getElementById('navLinks');
  if (mobileToggle && navLinks) {
    mobileToggle.addEventListener('click', () => {
      const open = navLinks.classList.toggle('open');
      mobileToggle.setAttribute('aria-expanded', String(open));
    });
    navLinks.querySelectorAll('a').forEach((a) => {
      a.addEventListener('click', () => {
        navLinks.classList.remove('open');
        mobileToggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // 2. Hero Interactive Studio Frame Switcher
  const heroTabs = document.querySelectorAll('.studio-nav-item[data-hero-tab]');
  const heroViewTitle = document.getElementById('heroViewTitle');
  const heroModeBadge = document.getElementById('heroModeBadge');
  const heroScaleBadge = document.getElementById('heroScaleBadge');
  const heroResChip = document.getElementById('heroResChip');
  const heroMetaIn = document.getElementById('heroMetaIn');
  const heroMetaOut = document.getElementById('heroMetaOut');
  const heroMetaPipe = document.getElementById('heroMetaPipe');
  const heroMetaSafe = document.getElementById('heroMetaSafe');
  const inspEngine = document.getElementById('inspEngine');
  const inspModel = document.getElementById('inspModel');
  const inspTile = document.getElementById('inspTile');
  const inspExport = document.getElementById('inspExport');

  const heroStates = {
    image: {
      title: 'Image Upscaler Workspace',
      mode: 'Before / After Split',
      scale: '2\u00d7 Scale',
      chip: 'Balanced \u2022 Tile 200',
      mIn: '1254 \u00d7 1254 (PNG)',
      mOut: '2508 \u00d7 2508',
      mPipe: 'RealESRGAN x4plus',
      mSafe: 'sRGB \u2022 Safe EXIF',
      engine: 'Vulkan GPU AI',
      model: 'RealESRGAN x4plus',
      tile: '200 px',
      exp: 'JPEG 95% (sRGB)',
    },
    video: {
      title: 'Video Upscaler Workspace',
      mode: 'Timeline + Frame Step',
      scale: '1080p \u2192 4K',
      chip: 'Balanced \u2022 Batch 8',
      mIn: '1920 \u00d7 1080 (MP4)',
      mOut: '3840 \u00d7 2160 (4K)',
      mPipe: 'FFmpeg + AnimeVideo v3',
      mSafe: 'Audio Copy Synced',
      engine: 'Vulkan + FFmpeg 7.1',
      model: 'RealESR AnimeVideo v3',
      tile: '200 px',
      exp: 'MP4 H.264 (CRF 18)',
    },
    batch: {
      title: 'Batch Processing Queue',
      mode: 'Sequential Queue',
      scale: 'Images & Videos',
      chip: 'GPU-Safe Queue',
      mIn: 'Folder Import',
      mOut: 'Auto Naming',
      mPipe: 'Sequential Inference',
      mSafe: 'History Logged',
      engine: 'Vulkan GPU AI',
      model: 'Per-Job Config',
      tile: 'Adaptive',
      exp: 'Auto Output Folder',
    },
    lowres: {
      title: 'Low Resource Mode',
      mode: '4 GB RAM Safe',
      scale: 'Quality Preserved',
      chip: 'Ultra Low \u2022 Tile 64',
      mIn: 'Any Supported Media',
      mOut: 'Full Target Scale',
      mPipe: '1 Thread \u2022 Batch 2',
      mSafe: 'RAM Guard Active',
      engine: 'Low-Priority Vulkan/CPU',
      model: 'Single-Model Load',
      tile: '64 px',
      exp: 'Zero RAM Exhaustion',
    },
  };

  heroTabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      heroTabs.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      const s = heroStates[btn.dataset.heroTab];
      if (!s) return;
      heroViewTitle.textContent = s.title;
      heroModeBadge.textContent = s.mode;
      heroScaleBadge.textContent = s.scale;
      heroResChip.textContent = s.chip;
      heroMetaIn.textContent = s.mIn;
      heroMetaOut.textContent = s.mOut;
      heroMetaPipe.textContent = s.mPipe;
      heroMetaSafe.textContent = s.mSafe;
      inspEngine.textContent = s.engine;
      inspModel.textContent = s.model;
      inspTile.textContent = s.tile;
      inspExport.textContent = s.exp;
    });
  });

  // 3. 6-Area Tabbed Product Showcase
  const showcaseTabs = document.querySelectorAll('.showcase-tab[data-tab]');
  const showcasePanels = document.querySelectorAll('.showcase-panel');
  showcaseTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      showcaseTabs.forEach((t) => t.classList.remove('active'));
      showcasePanels.forEach((p) => p.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById(`panel-${tab.dataset.tab}`)?.classList.add('active');
    });
  });

  // 4. Interactive Before & After Comparison Slider + Detail Zoom
  const viewport = document.getElementById('compareViewport');
  const beforeWrap = document.getElementById('compareBeforeWrap');
  const divider = document.getElementById('compareDivider');
  const handle = document.getElementById('compareHandle');
  const zoomBtn = document.getElementById('zoomToggleBtn');

  let splitPct = 50;
  const updateSlider = (pct) => {
    splitPct = Math.max(0, Math.min(100, pct));
    if (beforeWrap) beforeWrap.style.clipPath = `inset(0 ${100 - splitPct}% 0 0)`;
    if (divider) divider.style.left = `${splitPct}%`;
    if (handle) handle.style.left = `${splitPct}%`;
    viewport?.setAttribute('aria-valuenow', String(Math.round(splitPct)));
  };

  if (viewport) {
    let dragging = false;
    const setFromX = (clientX) => {
      const rect = viewport.getBoundingClientRect();
      updateSlider(((clientX - rect.left) / rect.width) * 100);
    };
    viewport.addEventListener('pointerdown', (e) => {
      dragging = true;
      viewport.setPointerCapture(e.pointerId);
      setFromX(e.clientX);
    });
    viewport.addEventListener('pointermove', (e) => { if (dragging) setFromX(e.clientX); });
    viewport.addEventListener('pointerup', () => { dragging = false; });
    viewport.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowLeft') updateSlider(splitPct - 4);
      if (e.key === 'ArrowRight') updateSlider(splitPct + 4);
    });
    updateSlider(50);
  }

  zoomBtn?.addEventListener('click', () => {
    const zoomed = viewport?.classList.toggle('zoomed');
    zoomBtn.textContent = zoomed ? '1\u00d7 Normal View' : '2\u00d7 Detail Zoom';
  });

  // 5. Toast Helper
  const toastEl = document.getElementById('suiToast');
  let toastTimer = null;
  const showToast = (msg) => {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2600);
  };

  // 6. Configurable Release Metadata & Real Installer Download
  let releaseData = null;
  const relVersion = document.getElementById('relVersion');
  const relSize = document.getElementById('relSize');
  const relDate = document.getElementById('relDate');
  const relPlatform = document.getElementById('relPlatform');
  const downloadBtn = document.getElementById('downloadBtn');
  const downloadBtnText = document.getElementById('downloadBtnText');
  const checksumRow = document.getElementById('checksumRow');
  const relSha256 = document.getElementById('relSha256');
  const copyShaBtn = document.getElementById('copyShaBtn');
  const dlProgressWrap = document.getElementById('dlProgressWrap');
  const dlProgressFill = document.getElementById('dlProgressFill');
  const dlStatusText = document.getElementById('dlStatusText');
  const dlPctText = document.getElementById('dlPctText');
  const fallbackReleaseLink = document.getElementById('fallbackReleaseLink');

  const applyReleaseMeta = (data) => {
    releaseData = data;
    relPlatform.textContent = data.platform || 'Windows 10 / 11 (64-bit)';
    relVersion.textContent = data.version ? `v${data.version}` : 'Coming Soon';
    relSize.textContent = data.file_size_formatted || 'Pending';
    relDate.textContent = data.release_date || 'Pending';

    if (fallbackReleaseLink) {
      if (data.release_page_url && /^https?:\/\//i.test(data.release_page_url)) {
        fallbackReleaseLink.href = data.release_page_url;
        fallbackReleaseLink.style.display = 'inline-flex';
      } else {
        fallbackReleaseLink.style.display = 'none';
      }
    }

    if (!data.available || !data.download_url) {
      downloadBtnText.textContent = 'COMING SOON';
      downloadBtn.disabled = true;
      return;
    }

    downloadBtnText.textContent = 'DOWNLOAD FOR WINDOWS';
    downloadBtn.disabled = false;
    if (data.sha256) {
      checksumRow.style.display = 'flex';
      relSha256.textContent = data.sha256;
    }
  };

  fetch('/api/website/release')
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then(applyReleaseMeta)
    .catch(() => {
      fetch('release.json')
        .then((r) => (r.ok ? r.json() : Promise.reject()))
        .then((data) => {
          if (data.download_url && data.download_url.startsWith('/api/')) {
            data.available = false;
            data.download_url = '';
          }
          applyReleaseMeta(data);
        })
        .catch(() => applyReleaseMeta({ available: false }));
    });

  copyShaBtn?.addEventListener('click', () => {
    if (relSha256.textContent) {
      navigator.clipboard?.writeText(relSha256.textContent);
      copyShaBtn.textContent = 'Copied';
      showToast('SHA-256 checksum copied to clipboard');
      setTimeout(() => { copyShaBtn.textContent = 'Copy'; }, 1800);
    }
  });

  downloadBtn?.addEventListener('click', async () => {
    if (!releaseData || !releaseData.available || !releaseData.download_url) return;
    const url = releaseData.download_url;
    const filename = releaseData.filename || 'IMAGINE-Windows-x64-Setup.zip';

    try {
      dlProgressWrap.classList.add('active');
      dlStatusText.textContent = `Downloading ${filename}...`;
      dlPctText.textContent = '0%';
      dlProgressFill.style.width = '0%';

      const resp = await fetch(url);
      if (!resp.ok || !resp.body) throw new Error('Stream unavailable');

      const total = Number(resp.headers.get('Content-Length')) || releaseData.file_size_bytes || 0;
      const reader = resp.body.getReader();
      const chunks = [];
      let received = 0;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value);
        received += value.length;
        if (total > 0) {
          const pct = Math.min(100, Math.round((received / total) * 100));
          dlPctText.textContent = `${pct}%`;
          dlProgressFill.style.width = `${pct}%`;
        }
      }

      const blob = new Blob(chunks, { type: 'application/zip' });
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(blobUrl);

      dlStatusText.textContent = `Download complete (${filename}). Extract and run Setup.bat.`;
      dlPctText.textContent = '100%';
      dlProgressFill.style.width = '100%';
    } catch (_) {
      // Cross-origin GitHub Release redirects may block fetch() streaming; fall back to direct browser download
      try {
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.rel = 'noopener noreferrer';
        document.body.appendChild(a);
        a.click();
        a.remove();
        dlStatusText.textContent = `Download started via browser for ${filename}.`;
        showToast(`Starting download: ${filename}`);
      } catch (err) {
        dlStatusText.textContent = 'Direct download failed. Please use the GitHub Release Page link.';
        showToast('Download failed. Use the fallback release link.');
      }
    }
  });

  // 7. Modals
  const modal = document.getElementById('infoModal');
  const modalTitle = document.getElementById('modalTitle');
  const modalBody = document.getElementById('modalBody');
  const closeModalBtn = document.getElementById('closeModalBtn');

  const openModal = (title, htmlContent) => {
    modalTitle.textContent = title;
    modalBody.innerHTML = htmlContent;
    modal.classList.add('open');
  };

  const showReleaseNotes = () => {
    const notes = (releaseData && Array.isArray(releaseData.release_notes))
      ? releaseData.release_notes
      : ['Version 2.0.0: Full AI Image & Video Upscaling Studio for Windows 10/11 64-bit.'];
    openModal(`IMAGINE ${releaseData?.version ? 'v' + releaseData.version : ''} Release Notes`, `<ul>${notes.map((n) => `<li>${n}</li>`).join('')}</ul>`);
  };

  document.getElementById('releaseNotesBtn')?.addEventListener('click', showReleaseNotes);
  document.getElementById('footerReleaseNotesBtn')?.addEventListener('click', showReleaseNotes);
  document.querySelectorAll('[data-modal]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.dataset.modal === 'privacy') {
        openModal('Privacy Policy', '<p style="color:var(--fg-muted)">IMAGINE processes all images and videos 100% locally on your Windows device. No media is uploaded to external servers.</p>');
      } else {
        openModal('Terms of Use', '<p style="color:var(--fg-muted)">IMAGINE is provided for local creative image and video enhancement on Windows 10 and Windows 11 (64-bit).</p>');
      }
    });
  });
  closeModalBtn?.addEventListener('click', () => modal.classList.remove('open'));
  modal?.addEventListener('click', (e) => { if (e.target === modal) modal.classList.remove('open'); });
})();
