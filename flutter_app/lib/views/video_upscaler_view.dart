// ignore_for_file: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:async';
import 'dart:html' as html;
import 'dart:math' as math;
import 'dart:ui_web' as ui_web;

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/app_models.dart';
import '../providers/app_state.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';
import '../widgets/gradient_button.dart';
import '../widgets/status_badge.dart';
import '../widgets/studio_widgets.dart';

class VideoUpscalerView extends StatefulWidget {
  const VideoUpscalerView({super.key});

  @override
  State<VideoUpscalerView> createState() => _VideoUpscalerViewState();
}

class _VideoUpscalerViewState extends State<VideoUpscalerView> {
  static int _viewCounter = 0;
  late String _viewType;
  html.DivElement? _containerEl;
  html.VideoElement? _videoEl;
  String? _loadedSrc;

  bool _isPlaying = false;
  double _currentTime = 0.0;
  double _duration = 0.0;
  double _volume = 1.0;
  bool _isMuted = false;

  bool _showEnhancedPreview = false;
  bool _compareMode = false;
  double _compareSplit = 0.5;

  final TextEditingController _bitrateCtrl = TextEditingController();
  final TextEditingController _filenameCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _viewCounter++;
    _viewType = 'imagine-video-player-$_viewCounter';
    _registerVideoElement();
  }

  void _registerVideoElement() {
    _containerEl = html.DivElement()
      ..style.width = '100%'
      ..style.height = '100%'
      ..style.backgroundColor = '#0F172A'
      ..style.display = 'flex'
      ..style.alignItems = 'center'
      ..style.justifyContent = 'center'
      ..style.overflow = 'hidden';

    _videoEl = html.VideoElement()
      ..style.width = '100%'
      ..style.height = '100%'
      ..style.objectFit = 'contain'
      ..controls = false
      ..preload = 'metadata';

    _videoEl!.onLoadedMetadata.listen((_) {
      if (!mounted) return;
      final d = _videoEl!.duration;
      setState(() {
        _duration = d.isFinite ? d.toDouble() : 0.0;
      });
    });

    _videoEl!.onTimeUpdate.listen((_) {
      if (!mounted) return;
      setState(() {
        _currentTime = _videoEl!.currentTime.toDouble();
      });
    });

    _videoEl!.onPlay.listen((_) {
      if (mounted) setState(() => _isPlaying = true);
    });

    _videoEl!.onPause.listen((_) {
      if (mounted) setState(() => _isPlaying = false);
    });

    _videoEl!.onEnded.listen((_) {
      if (mounted) setState(() => _isPlaying = false);
    });

    _containerEl!.append(_videoEl!);

    ui_web.platformViewRegistry.registerViewFactory(
      _viewType,
      (int viewId) => _containerEl!,
    );
  }

  @override
  void dispose() {
    _videoEl?.pause();
    _bitrateCtrl.dispose();
    _filenameCtrl.dispose();
    super.dispose();
  }

  void _syncVideoSource(AppState state) {
    final activePath = (_showEnhancedPreview && state.upscaledVideoPath != null)
        ? state.upscaledVideoPath
        : state.selectedVideoPath;
    if (activePath == null) {
      if (_loadedSrc != null) {
        _videoEl?.pause();
        _videoEl?.src = '';
        _loadedSrc = null;
      }
      return;
    }
    final url = state.api.getVideoPreviewUrl(activePath);
    if (_loadedSrc != url) {
      final prevTime = _currentTime;
      _loadedSrc = url;
      _videoEl?.src = url;
      _videoEl?.load();
      if (prevTime > 0 && _showEnhancedPreview) {
        Timer(const Duration(milliseconds: 250), () {
          if (_videoEl != null && prevTime < (_videoEl!.duration.isFinite ? _videoEl!.duration : 99999)) {
            _videoEl!.currentTime = prevTime;
          }
        });
      }
    }
  }

  void _togglePlayPause() {
    if (_videoEl == null) return;
    if (_videoEl!.paused) {
      _videoEl!.play();
    } else {
      _videoEl!.pause();
    }
  }

  void _seekTo(double seconds) {
    if (_videoEl == null) return;
    final clamped = seconds.clamp(0.0, _duration > 0 ? _duration : 0.0);
    _videoEl!.currentTime = clamped;
    setState(() => _currentTime = clamped);
  }

  void _stepFrame(int delta, double fps) {
    if (_videoEl == null) return;
    _videoEl!.pause();
    final step = 1.0 / (fps > 0 ? fps : 30.0);
    _seekTo(_currentTime + delta * step);
  }

  void _toggleFullscreen() {
    _containerEl?.requestFullscreen();
  }

  String _fmtTime(double sec) {
    if (!sec.isFinite || sec < 0) return '00:00';
    final total = sec.floor();
    final m = (total ~/ 60).toString().padLeft(2, '0');
    final s = (total % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  String _computeProjectedDimensions(VideoMetadata? meta, VideoUpscaleOptions opts) {
    if (meta == null || meta.width <= 0 || meta.height <= 0) return '--';
    int outW = meta.width * opts.scale;
    int outH = meta.height * opts.scale;
    final presets = {
      '720p': [1280, 720],
      '1080p': [1920, 1080],
      '1440p': [2560, 1440],
      '4k': [3840, 2160],
    };
    final box = presets[opts.targetResolution];
    if (box != null) {
      final ratio = math.min(box[0] / meta.width, box[1] / meta.height);
      outW = (meta.width * ratio).round();
      outH = (meta.height * ratio).round();
    }
    outW = math.max(2, (outW ~/ 2) * 2);
    outH = math.max(2, (outH ~/ 2) * 2);
    return '${outW}x$outH';
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    _syncVideoSource(state);

    final installedModels = state.models.where((m) => m.installed).toList();
    if (installedModels.isNotEmpty && !installedModels.any((m) => m.id == state.videoOptions.model)) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        state.updateVideoOptions((o) => o.model = installedModels.first.id);
      });
    }

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.xl),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // LEFT / MAIN WORKSPACE
          Expanded(
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _buildTopBar(state),
                  const SizedBox(height: AppSpacing.lg),
                  _buildPreviewCard(state),
                  const SizedBox(height: AppSpacing.lg),
                  if (state.selectedVideoMeta != null) ...[
                    _buildMetadataCard(state.selectedVideoMeta!, state.videoOptions),
                    const SizedBox(height: AppSpacing.lg),
                  ],
                  _buildProgressCard(state),
                ],
              ),
            ),
          ),
          if (MediaQuery.of(context).size.width >= 1120) ...[
            const SizedBox(width: AppSpacing.xl),
            // RIGHT SETTINGS PANEL
            SizedBox(
              width: AppSpacing.inspectorWidth,
              child: _buildSettingsPanel(state, installedModels),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildTopBar(AppState state) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: AppColors.hoverBlue,
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(Icons.movie_filter, color: AppColors.primaryBlue, size: 22),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  state.selectedVideoMeta?.filename ?? 'No video selected',
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppColors.primaryNavy,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 2),
                Text(
                  state.selectedVideoPath ?? 'Supports MP4, MOV, MKV, AVI, WEBM, WMV, M4V — Browse or drag & drop',
                  style: const TextStyle(fontSize: 12, color: AppColors.secondaryText),
                  overflow: TextOverflow.ellipsis,
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          GradientButton(
            text: 'Browse Video',
            icon: Icons.video_file_outlined,
            onPressed: state.isVideoUpscaling ? null : () => state.browseSingleVideo(),
          ),
        ],
      ),
    );
  }

  Widget _buildPreviewCard(AppState state) {
    final hasVideo = state.selectedVideoPath != null;
    final hasUpscaled = state.upscaledVideoPath != null;
    final fps = state.selectedVideoMeta?.fps ?? 30.0;

    return Container(
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Header controls
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: Row(
              children: [
                const Icon(Icons.play_circle_outline, color: AppColors.primaryBlue, size: 18),
                const SizedBox(width: 8),
                const Text(
                  'Video Preview & Comparison',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
                ),
                const Spacer(),
                if (hasUpscaled) ...[
                  ChoiceChip(
                    label: const Text('Original', style: TextStyle(fontSize: 12)),
                    selected: !_compareMode && !_showEnhancedPreview,
                    onSelected: (_) => setState(() {
                      _compareMode = false;
                      _showEnhancedPreview = false;
                    }),
                  ),
                  const SizedBox(width: 6),
                  ChoiceChip(
                    label: const Text('Enhanced', style: TextStyle(fontSize: 12)),
                    selected: !_compareMode && _showEnhancedPreview,
                    onSelected: (_) => setState(() {
                      _compareMode = false;
                      _showEnhancedPreview = true;
                    }),
                  ),
                  const SizedBox(width: 6),
                  ChoiceChip(
                    label: const Text('Before / After Frame', style: TextStyle(fontSize: 12)),
                    selected: _compareMode,
                    onSelected: (_) {
                      _videoEl?.pause();
                      setState(() => _compareMode = true);
                    },
                  ),
                ],
              ],
            ),
          ),
          const Divider(height: 1),
          // Video viewport
          AspectRatio(
            aspectRatio: 16 / 9,
            child: Container(
              color: const Color(0xFF0F172A),
              child: !hasVideo
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.ondemand_video, size: 54, color: Colors.white.withOpacity(0.3)),
                          const SizedBox(height: 12),
                          Text(
                            'Select a video to inspect metadata and preview',
                            style: TextStyle(color: Colors.white.withOpacity(0.75), fontSize: 14),
                          ),
                        ],
                      ),
                    )
                  : _compareMode && hasUpscaled
                      ? _buildBeforeAfterFrameCompare(state)
                      : HtmlElementView(viewType: _viewType),
            ),
          ),
          // Transport bar
          if (hasVideo)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Column(
                children: [
                  Row(
                    children: [
                      Text(
                        _fmtTime(_currentTime),
                        style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                      ),
                      Expanded(
                        child: Slider(
                          value: _currentTime.clamp(0.0, _duration > 0 ? _duration : 1.0),
                          min: 0.0,
                          max: _duration > 0 ? _duration : 1.0,
                          onChanged: (v) => _seekTo(v),
                        ),
                      ),
                      Text(
                        _fmtTime(_duration),
                        style: const TextStyle(fontSize: 12, color: AppColors.secondaryText),
                      ),
                    ],
                  ),
                  Row(
                    children: [
                      IconButton(
                        tooltip: 'Previous Frame (-1f)',
                        icon: const Icon(Icons.skip_previous, size: 20),
                        onPressed: () => _stepFrame(-1, fps),
                      ),
                      IconButton(
                        tooltip: _isPlaying ? 'Pause' : 'Play',
                        icon: Icon(_isPlaying ? Icons.pause_circle_filled : Icons.play_circle_fill,
                            size: 30, color: AppColors.primaryBlue),
                        onPressed: _togglePlayPause,
                      ),
                      IconButton(
                        tooltip: 'Next Frame (+1f)',
                        icon: const Icon(Icons.skip_next, size: 20),
                        onPressed: () => _stepFrame(1, fps),
                      ),
                      const SizedBox(width: 12),
                      IconButton(
                        tooltip: _isMuted ? 'Unmute' : 'Mute',
                        icon: Icon(_isMuted ? Icons.volume_off : Icons.volume_up, size: 19),
                        onPressed: () {
                          setState(() => _isMuted = !_isMuted);
                          if (_videoEl != null) _videoEl!.muted = _isMuted;
                        },
                      ),
                      SizedBox(
                        width: 90,
                        child: Slider(
                          value: _isMuted ? 0.0 : _volume,
                          min: 0.0,
                          max: 1.0,
                          onChanged: (v) {
                            setState(() {
                              _volume = v;
                              _isMuted = v == 0;
                            });
                            if (_videoEl != null) {
                              _videoEl!.volume = v;
                              _videoEl!.muted = _isMuted;
                            }
                          },
                        ),
                      ),
                      const Spacer(),
                      if (hasUpscaled)
                        TextButton.icon(
                          icon: const Icon(Icons.open_in_new, size: 16),
                          label: const Text('Open Output'),
                          onPressed: () => state.openFile(state.upscaledVideoPath!),
                        ),
                      IconButton(
                        tooltip: 'Fullscreen Preview',
                        icon: const Icon(Icons.fullscreen, size: 22),
                        onPressed: _toggleFullscreen,
                      ),
                    ],
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildBeforeAfterFrameCompare(AppState state) {
    final beforeUrl = state.api.getVideoFrameUrl(state.selectedVideoPath!, _currentTime);
    final afterUrl = state.api.getVideoFrameUrl(state.upscaledVideoPath!, _currentTime);
    return LayoutBuilder(
      builder: (context, constraints) {
        final w = constraints.maxWidth;
        return GestureDetector(
          onHorizontalDragUpdate: (d) {
            setState(() {
              _compareSplit = (d.localPosition.dx / w).clamp(0.05, 0.95);
            });
          },
          child: Stack(
            fit: StackFit.expand,
            children: [
              Image.network(afterUrl, fit: BoxFit.contain, gaplessPlayback: true),
              ClipRect(
                clipper: _LeftClipper(_compareSplit),
                child: Image.network(beforeUrl, fit: BoxFit.contain, gaplessPlayback: true),
              ),
              Positioned(
                left: w * _compareSplit - 1,
                top: 0,
                bottom: 0,
                child: Container(width: 2, color: Colors.white),
              ),
              Positioned(
                left: 12,
                top: 12,
                child: _tagPill('BEFORE (Original)'),
              ),
              Positioned(
                right: 12,
                top: 12,
                child: _tagPill('AFTER (AI Enhanced)'),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _tagPill(String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.black.withOpacity(0.65),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(text, style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600)),
    );
  }

  Widget _buildMetadataCard(VideoMetadata meta, VideoUpscaleOptions opts) {
    final projected = _computeProjectedDimensions(meta, opts);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Text('Video Stream Metadata',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryNavy)),
              const Spacer(),
              if (meta.isVfr)
                const StatusBadge(label: 'VFR Detected (Auto-Normalized)', isWarning: true),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 24,
            runSpacing: 10,
            children: [
              _metaCell('Original Resolution', '${meta.resolution} (${meta.aspectRatio})'),
              _metaCell('Projected Output', projected),
              _metaCell('Duration', meta.durationFormatted),
              _metaCell('Frame Rate', '${meta.fps.toStringAsFixed(2)} FPS (${meta.frameCount} frames)'),
              _metaCell('Video Codec', '${meta.videoCodec} (${meta.pixelFormat})'),
              _metaCell(
                'Audio Stream',
                meta.hasAudio ? '${meta.audioCodec} (${meta.audioSampleRate} Hz)' : 'No Audio',
              ),
              _metaCell('File Size', meta.sizeFormatted),
              _metaCell('Format', meta.format),
            ],
          ),
        ],
      ),
    );
  }

  Widget _metaCell(String label, String val) {
    return SizedBox(
      width: 170,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: const TextStyle(fontSize: 11, color: AppColors.secondaryText)),
          const SizedBox(height: 2),
          Text(val, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
        ],
      ),
    );
  }

  Widget _buildProgressCard(AppState state) {
    final etaStr = state.videoEtaSeconds != null
        ? _fmtTime(state.videoEtaSeconds!)
        : (state.isVideoUpscaling ? 'Calculating...' : '--');

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text(
                'Stage: ${state.videoStage}',
                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
              ),
              const Spacer(),
              Text(
                '${(state.videoProgress * 100).toStringAsFixed(1)}%',
                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryBlue),
              ),
            ],
          ),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: state.videoProgress,
              minHeight: 8,
              backgroundColor: AppColors.hoverBlue,
              valueColor: const AlwaysStoppedAnimation<Color>(AppColors.primaryBlue),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Text('Frames: ${state.videoProcessedFrames} / ${state.videoTotalFrames}',
                  style: const TextStyle(fontSize: 12, color: AppColors.secondaryText)),
              const SizedBox(width: 20),
              Text('Speed: ${state.videoFps.toStringAsFixed(2)} fps',
                  style: const TextStyle(fontSize: 12, color: AppColors.secondaryText)),
              const SizedBox(width: 20),
              Text('Remaining: $etaStr',
                  style: const TextStyle(fontSize: 12, color: AppColors.secondaryText)),
              const Spacer(),
              if (state.isVideoUpscaling)
                OutlinedButton.icon(
                  onPressed: () => state.cancelVideoUpscale(),
                  icon: const Icon(Icons.stop_circle_outlined, color: AppColors.errorRed, size: 16),
                  label: const Text('Cancel', style: TextStyle(color: AppColors.errorRed)),
                ),
            ],
          ),
          if (state.videoLogs.isNotEmpty) ...[
            const SizedBox(height: 10),
            Container(
              height: 95,
              width: double.infinity,
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: AppColors.inputBackground,
                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                border: Border.all(color: AppColors.border),
              ),
              child: ListView.builder(
                itemCount: state.videoLogs.length,
                itemBuilder: (_, i) => Text(
                  state.videoLogs[i],
                  style: const TextStyle(color: AppColors.primaryNavy, fontSize: 11, fontFamily: 'Consolas'),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildSettingsPanel(AppState state, List<AIModelInfo> installedModels) {
    final opts = state.videoOptions;
    final disabled = state.isVideoUpscaling;

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.border),
      ),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text('AI Video Configuration',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: AppColors.primaryNavy)),
            const SizedBox(height: 14),

            // Hardware status badge
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: AppColors.hoverBlue,
                borderRadius: BorderRadius.circular(8),
              ),
              child: Row(
                children: [
                  Icon(
                    state.engineStatus.vulkanReady ? Icons.memory : Icons.computer,
                    size: 16,
                    color: AppColors.primaryBlue,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      state.engineStatus.vulkanReady
                          ? 'GPU: ${state.engineStatus.primaryGpu}'
                          : 'CPU Fallback Active (Batch: ${state.engineStatus.recommendedVideoBatchSize})',
                      style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),

            _label('AI Model (Installed)'),
            DropdownButtonFormField<String>(
              value: installedModels.any((m) => m.id == opts.model)
                  ? opts.model
                  : (installedModels.isNotEmpty ? installedModels.first.id : null),
              isExpanded: true,
              items: installedModels
                  .map((m) => DropdownMenuItem(value: m.id, child: Text(m.name, style: const TextStyle(fontSize: 13))))
                  .toList(),
              onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.model = v ?? o.model),
            ),
            const SizedBox(height: 12),

            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Target Resolution'),
                      DropdownButtonFormField<String>(
                        value: opts.targetResolution,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 'original', child: Text('Original × Scale')),
                          DropdownMenuItem(value: '720p', child: Text('720p HD')),
                          DropdownMenuItem(value: '1080p', child: Text('1080p Full HD')),
                          DropdownMenuItem(value: '1440p', child: Text('1440p QHD')),
                          DropdownMenuItem(value: '4k', child: Text('4K UHD')),
                        ],
                        onChanged: disabled
                            ? null
                            : (v) => state.updateVideoOptions((o) => o.targetResolution = v ?? '1080p'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                SizedBox(
                  width: 90,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Factor'),
                      DropdownButtonFormField<int>(
                        value: opts.scale,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 2, child: Text('2x')),
                          DropdownMenuItem(value: 4, child: Text('4x')),
                        ],
                        onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.scale = v ?? 2),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            _label('AI Enhancement Strength: ${opts.aiStrength.round()}%'),
            Slider(
              value: opts.aiStrength,
              min: 0,
              max: 100,
              divisions: 20,
              onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.aiStrength = v),
            ),

            _label('FFmpeg Noise Reduction: ${opts.noiseReduction.round()}%'),
            Slider(
              value: opts.noiseReduction,
              min: 0,
              max: 100,
              divisions: 20,
              onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.noiseReduction = v),
            ),

            _label('FFmpeg Sharpening: ${opts.sharpening.round()}%'),
            Slider(
              value: opts.sharpening,
              min: 0,
              max: 100,
              divisions: 20,
              onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.sharpening = v),
            ),

            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Deblocking Filter (FFmpeg)', style: TextStyle(fontSize: 13)),
              value: opts.deblocking,
              onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.deblocking = v),
            ),

            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Frame Quality'),
                      DropdownButtonFormField<String>(
                        value: opts.frameQuality,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 'fast', child: Text('Fast')),
                          DropdownMenuItem(value: 'balanced', child: Text('Balanced')),
                          DropdownMenuItem(value: 'high', child: Text('High (TTA)')),
                        ],
                        onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.frameQuality = v ?? 'balanced'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Output FPS'),
                      DropdownButtonFormField<double>(
                        value: opts.outputFps,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 0.0, child: Text('Original')),
                          DropdownMenuItem(value: 24.0, child: Text('24 fps')),
                          DropdownMenuItem(value: 30.0, child: Text('30 fps')),
                          DropdownMenuItem(value: 60.0, child: Text('60 fps')),
                        ],
                        onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.outputFps = v ?? 0.0),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Format & Codec'),
                      DropdownButtonFormField<String>(
                        value: opts.outputFormat,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 'mp4_h264', child: Text('MP4 (H.264)')),
                          DropdownMenuItem(value: 'mp4_h265', child: Text('MP4 (H.265 / HEVC)')),
                          DropdownMenuItem(value: 'mkv', child: Text('MKV (H.264)')),
                        ],
                        onChanged: disabled
                            ? null
                            : (v) => state.updateVideoOptions((o) => o.outputFormat = v ?? 'mp4_h264'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Quality Preset'),
                      DropdownButtonFormField<String>(
                        value: opts.qualityPreset,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 'lossless', child: Text('Near Lossless')),
                          DropdownMenuItem(value: 'high', child: Text('High Quality')),
                          DropdownMenuItem(value: 'balanced', child: Text('Balanced')),
                          DropdownMenuItem(value: 'compact', child: Text('Compact')),
                        ],
                        onChanged: disabled
                            ? null
                            : (v) => state.updateVideoOptions((o) => o.qualityPreset = v ?? 'high'),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Audio Mode'),
                      DropdownButtonFormField<String>(
                        value: opts.audioMode,
                        isExpanded: true,
                        items: const [
                          DropdownMenuItem(value: 'copy', child: Text('Copy Original')),
                          DropdownMenuItem(value: 'aac', child: Text('AAC 192k')),
                          DropdownMenuItem(value: 'none', child: Text('No Audio')),
                        ],
                        onChanged: disabled ? null : (v) => state.updateVideoOptions((o) => o.audioMode = v ?? 'copy'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _label('Custom Bitrate (kbps)'),
                      TextField(
                        controller: _bitrateCtrl,
                        enabled: !disabled,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(hintText: 'Auto CRF', isDense: true),
                        onChanged: (v) => state.updateVideoOptions(
                          (o) => o.customBitrateKbps = int.tryParse(v) ?? 0,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            _label('Output Filename (optional)'),
            TextField(
              controller: _filenameCtrl,
              enabled: !disabled,
              decoration: const InputDecoration(hintText: 'Auto-generated if empty', isDense: true),
              onChanged: (v) => state.updateVideoOptions((o) => o.outputFilename = v),
            ),
            const SizedBox(height: 10),

            OutlinedButton.icon(
              onPressed: disabled ? null : () => state.pickVideoOutputFolder(),
              icon: const Icon(Icons.folder_open, size: 16),
              label: Text(
                opts.outputFolder.isEmpty ? 'Select Output Folder' : opts.outputFolder,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 12),
              ),
            ),
            const SizedBox(height: 16),

            GradientButton(
              text: state.isVideoUpscaling ? 'Upscaling Video...' : 'Start AI Video Upscale',
              icon: Icons.auto_awesome,
              isLoading: state.isVideoUpscaling,
              onPressed: (state.selectedVideoPath == null || state.isVideoUpscaling)
                  ? null
                  : () => state.startSingleVideoUpscale(),
            ),
          ],
        ),
      ),
    );
  }

  Widget _label(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Text(text, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
    );
  }
}

class _LeftClipper extends CustomClipper<Rect> {
  final double split;
  _LeftClipper(this.split);

  @override
  Rect getClip(Size size) => Rect.fromLTWH(0, 0, size.width * split, size.height);

  @override
  bool shouldReclip(covariant _LeftClipper oldClipper) => oldClipper.split != split;
}
