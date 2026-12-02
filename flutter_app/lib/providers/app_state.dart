import 'dart:async';
import 'package:flutter/material.dart';
import '../models/app_models.dart';
import '../services/api_service.dart';

class AppState extends ChangeNotifier {
  final ApiService api = ApiService();

  int _currentIndex = 0;
  int get currentIndex => _currentIndex;

  EngineStatus _engineStatus = EngineStatus.initial();
  EngineStatus get engineStatus => _engineStatus;

  AppStatistics _statistics = AppStatistics.zero();
  AppStatistics get statistics => _statistics;

  List<HistoryRecord> _history = [];
  List<HistoryRecord> get history => _history;

  List<AIModelInfo> _models = [];
  List<AIModelInfo> get models => _models;

  ProcessingSettings _settings = ProcessingSettings();
  ProcessingSettings get settings => _settings;

  bool _isLoading = false;
  bool get isLoading => _isLoading;

  String? _errorMessage;
  String? get errorMessage => _errorMessage;

  String? _successMessage;
  String? get successMessage => _successMessage;

  // Workspace single image state
  String? _selectedImagePath;
  String? get selectedImagePath => _selectedImagePath;

  ImageMetadata? _selectedImageMeta;
  ImageMetadata? get selectedImageMeta => _selectedImageMeta;

  String? _upscaledImagePath;
  String? get upscaledImagePath => _upscaledImagePath;

  bool _isUpscaling = false;
  bool get isUpscaling => _isUpscaling;

  double _upscaleProgress = 0.0;
  double get upscaleProgress => _upscaleProgress;

  String _upscaleStatusText = 'Ready';
  String get upscaleStatusText => _upscaleStatusText;

  final List<String> _workspaceLogs = [];
  List<String> get workspaceLogs => List.unmodifiable(_workspaceLogs);

  // Batch processing state
  List<String> _batchFiles = [];
  List<String> get batchFiles => _batchFiles;

  String? _batchFolder;
  String? get batchFolder => _batchFolder;

  bool _isBatchProcessing = false;
  bool get isBatchProcessing => _isBatchProcessing;

  double _batchOverallProgress = 0.0;
  double get batchOverallProgress => _batchOverallProgress;

  double _batchCurrentItemProgress = 0.0;
  double get batchCurrentItemProgress => _batchCurrentItemProgress;

  int _batchCurrentIndex = 0;
  int get batchCurrentIndex => _batchCurrentIndex;

  int _batchTotalFiles = 0;
  int get batchTotalFiles => _batchTotalFiles;

  int _batchSuccessCount = 0;
  int get batchSuccessCount => _batchSuccessCount;

  int _batchFailedCount = 0;
  int get batchFailedCount => _batchFailedCount;

  String _batchCurrentFilename = '';
  String get batchCurrentFilename => _batchCurrentFilename;

  String _batchCurrentItemStatus = '';
  String get batchCurrentItemStatus => _batchCurrentItemStatus;

  final List<String> _batchLogs = [];
  List<String> get batchLogs => List.unmodifiable(_batchLogs);

  // Video Upscaler state
  List<VideoHistoryRecord> _videoHistory = [];
  List<VideoHistoryRecord> get videoHistory => _videoHistory;

  String? _selectedVideoPath;
  String? get selectedVideoPath => _selectedVideoPath;

  VideoMetadata? _selectedVideoMeta;
  VideoMetadata? get selectedVideoMeta => _selectedVideoMeta;

  String? _upscaledVideoPath;
  String? get upscaledVideoPath => _upscaledVideoPath;

  VideoUpscaleOptions _videoOptions = VideoUpscaleOptions();
  VideoUpscaleOptions get videoOptions => _videoOptions;

  bool _isVideoUpscaling = false;
  bool get isVideoUpscaling => _isVideoUpscaling;

  String _videoStage = 'Ready';
  String get videoStage => _videoStage;

  int _videoProcessedFrames = 0;
  int get videoProcessedFrames => _videoProcessedFrames;

  int _videoTotalFrames = 0;
  int get videoTotalFrames => _videoTotalFrames;

  double _videoProgress = 0.0;
  double get videoProgress => _videoProgress;

  double _videoFps = 0.0;
  double get videoFps => _videoFps;

  double? _videoEtaSeconds;
  double? get videoEtaSeconds => _videoEtaSeconds;

  final List<String> _videoLogs = [];
  List<String> get videoLogs => List.unmodifiable(_videoLogs);

  // Batch Video Processing state
  List<String> _batchVideoFiles = [];
  List<String> get batchVideoFiles => _batchVideoFiles;

  String? _batchVideoFolder;
  String? get batchVideoFolder => _batchVideoFolder;

  bool _isBatchVideoProcessing = false;
  bool get isBatchVideoProcessing => _isBatchVideoProcessing;

  double _batchVideoOverallProgress = 0.0;
  double get batchVideoOverallProgress => _batchVideoOverallProgress;

  double _batchVideoCurrentItemProgress = 0.0;
  double get batchVideoCurrentItemProgress => _batchVideoCurrentItemProgress;

  int _batchVideoCurrentIndex = 0;
  int get batchVideoCurrentIndex => _batchVideoCurrentIndex;

  int _batchVideoTotalFiles = 0;
  int get batchVideoTotalFiles => _batchVideoTotalFiles;

  int _batchVideoSuccessCount = 0;
  int get batchVideoSuccessCount => _batchVideoSuccessCount;

  int _batchVideoFailedCount = 0;
  int get batchVideoFailedCount => _batchVideoFailedCount;

  String _batchVideoCurrentFilename = '';
  String get batchVideoCurrentFilename => _batchVideoCurrentFilename;

  String _batchVideoCurrentStage = '';
  String get batchVideoCurrentStage => _batchVideoCurrentStage;

  final Map<String, String> _batchVideoStatuses = {};
  Map<String, String> get batchVideoStatuses => Map.unmodifiable(_batchVideoStatuses);

  final List<String> _batchVideoLogs = [];
  List<String> get batchVideoLogs => List.unmodifiable(_batchVideoLogs);

  Timer? _statusTimer;

  AppState() {
    initialize();
  }

  Future<void> initialize() async {
    _isLoading = true;
    notifyListeners();
    try {
      await refreshAll();
    } catch (e) {
      _errorMessage = 'Could not connect to backend engine: $e';
    } finally {
      _isLoading = false;
      notifyListeners();
    }

    // Refresh status periodically (paused during heavy jobs in Low Resource Mode)
    _statusTimer = Timer.periodic(const Duration(seconds: 10), (_) {
      final lowMode = _settings.lowResourceMode ||
          (_engineStatus.resources['low_resource_mode'] == true);
      final busy = _isUpscaling || _isBatchProcessing || _isVideoUpscaling || _isBatchVideoProcessing;
      if (lowMode && busy) return;
      refreshStatus();
    });
  }

  @override
  void dispose() {
    _statusTimer?.cancel();
    super.dispose();
  }

  void setPage(int index) {
    _currentIndex = index;
    notifyListeners();
    if (index == 0) refreshStatistics();
    if (index == 3) {
      refreshHistory();
      refreshVideoHistory();
    }
    if (index == 4) refreshModels();
  }

  Future<void> refreshAll() async {
    await Future.wait([
      refreshStatus(),
      refreshStatistics(),
      refreshHistory(),
      refreshVideoHistory(),
      refreshSettings(),
      refreshModels(),
    ]);
  }

  Future<void> refreshStatus() async {
    try {
      _engineStatus = await api.getStatus();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> refreshStatistics() async {
    try {
      _statistics = await api.getStats();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> refreshHistory() async {
    try {
      _history = await api.getHistory();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> refreshSettings() async {
    try {
      _settings = await api.getSettings();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> refreshModels() async {
    try {
      _models = await api.getModelsInfo();
      notifyListeners();
    } catch (_) {}
  }

  void updateSettings(ProcessingSettings newSettings) {
    _settings = newSettings;
    notifyListeners();
  }

  Future<void> saveSettingsToBackend() async {
    try {
      await api.saveSettings(_settings);
      _successMessage = 'Settings saved persistently.';
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Failed to save settings: $e';
      notifyListeners();
    }
  }

  Future<void> resetSettingsToDefaults() async {
    try {
      _settings = await api.resetSettings();
      _successMessage = 'Settings reset to original defaults.';
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Failed to reset settings: $e';
      notifyListeners();
    }
  }

  Future<void> deleteHistory(String id) async {
    try {
      await api.deleteHistoryItem(id);
      await refreshHistory();
      await refreshStatistics();
    } catch (e) {
      _errorMessage = 'Failed to delete record: $e';
      notifyListeners();
    }
  }

  Future<void> clearAllHistory() async {
    try {
      await api.clearHistory();
      await refreshHistory();
      await refreshStatistics();
      _successMessage = 'Processing history cleared.';
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Failed to clear history: $e';
      notifyListeners();
    }
  }

  // Single Image Workspace Actions
  Future<void> pickSingleImage() async {
    try {
      final path = await api.pickFile();
      if (path != null) {
        await selectImage(path);
      }
    } catch (e) {
      _errorMessage = 'Failed to open file picker: $e';
      notifyListeners();
    }
  }

  Future<void> selectImage(String path) async {
    _selectedImagePath = path;
    _upscaledImagePath = null;
    _upscaleProgress = 0.0;
    _upscaleStatusText = 'Ready to upscale';
    _workspaceLogs.clear();
    notifyListeners();

    try {
      _selectedImageMeta = await api.getImageInfo(path);
    } catch (e) {
      _errorMessage = 'Error loading image metadata: $e';
    }
    notifyListeners();
  }

  void clearWorkspace() {
    _selectedImagePath = null;
    _selectedImageMeta = null;
    _upscaledImagePath = null;
    _upscaleProgress = 0.0;
    _upscaleStatusText = 'Ready';
    _workspaceLogs.clear();
    notifyListeners();
  }

  Future<void> startSingleUpscale() async {
    if (_selectedImagePath == null || _isUpscaling) return;

    _isUpscaling = true;
    _upscaleProgress = 0.05;
    _upscaleStatusText = 'Initializing pipeline...';
    _workspaceLogs.clear();
    _upscaledImagePath = null;
    notifyListeners();

    try {
      final stream = api.streamSingleUpscale(_selectedImagePath!, _settings);
      await for (final event in stream) {
        final evType = event['event'];
        if (evType == 'progress') {
          _upscaleProgress = (event['percentage'] as num).toDouble() / 100.0;
          _upscaleStatusText = event['status_text'] ?? '';
          notifyListeners();
        } else if (evType == 'log') {
          _workspaceLogs.add(event['message'] ?? '');
          notifyListeners();
        } else if (evType == 'complete') {
          _upscaleProgress = 1.0;
          _upscaleStatusText = 'Finished successfully';
          _upscaledImagePath = event['target_path'];
          _successMessage = 'Image upscaled successfully: ${event['output_filename']}';
          await refreshStatistics();
          await refreshHistory();
          notifyListeners();
        } else if (evType == 'error') {
          _errorMessage = event['message'] ?? 'Upscaling error';
          _upscaleStatusText = 'Error';
          notifyListeners();
        }
      }
    } catch (e) {
      _errorMessage = 'Upscaling failed: $e';
      _upscaleStatusText = 'Failed';
    } finally {
      _isUpscaling = false;
      notifyListeners();
    }
  }

  Future<void> cancelSingleUpscale() async {
    try {
      await api.cancelProcessing();
      _upscaleStatusText = 'Cancelled by user';
      _isUpscaling = false;
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Cancel failed: $e';
      notifyListeners();
    }
  }

  // Batch Processing Actions
  Future<void> pickBatchFiles() async {
    try {
      final files = await api.pickMultipleFiles();
      if (files.isNotEmpty) {
        _batchFiles = files;
        _batchFolder = null;
        _batchTotalFiles = files.length;
        _batchCurrentIndex = 0;
        _batchOverallProgress = 0.0;
        _batchSuccessCount = 0;
        _batchFailedCount = 0;
        _batchLogs.clear();
        notifyListeners();
      }
    } catch (e) {
      _errorMessage = 'Error selecting files: $e';
      notifyListeners();
    }
  }

  Future<void> pickBatchFolder() async {
    try {
      final folder = await api.pickFolder();
      if (folder != null) {
        _batchFolder = folder;
        _batchFiles.clear();
        _batchTotalFiles = 0;
        _batchCurrentIndex = 0;
        _batchOverallProgress = 0.0;
        _batchSuccessCount = 0;
        _batchFailedCount = 0;
        _batchLogs.clear();
        notifyListeners();
      }
    } catch (e) {
      _errorMessage = 'Error selecting folder: $e';
      notifyListeners();
    }
  }

  Future<void> startBatchProcessing() async {
    if (_isBatchProcessing) return;
    if (_batchFiles.isEmpty && _batchFolder == null) {
      _errorMessage = 'Please select images or a folder first.';
      notifyListeners();
      return;
    }

    _isBatchProcessing = true;
    _batchOverallProgress = 0.0;
    _batchCurrentItemProgress = 0.0;
    _batchSuccessCount = 0;
    _batchFailedCount = 0;
    _batchLogs.clear();
    notifyListeners();

    try {
      final stream = api.streamBatchUpscale(
        filePaths: _batchFiles.isNotEmpty ? _batchFiles : null,
        folderPath: _batchFolder,
        settings: _settings,
      );

      await for (final event in stream) {
        final evType = event['event'];
        if (evType == 'batch_progress') {
          _batchOverallProgress = (event['percentage'] as num).toDouble() / 100.0;
          _batchCurrentIndex = event['current_index'] ?? 0;
          _batchTotalFiles = event['total_files'] ?? 0;
          _batchSuccessCount = event['success_count'] ?? 0;
          _batchFailedCount = event['failed_count'] ?? 0;
          _batchCurrentFilename = event['current_filename'] ?? '';
          notifyListeners();
        } else if (evType == 'item_progress') {
          _batchCurrentItemProgress = (event['percentage'] as num).toDouble() / 100.0;
          _batchCurrentItemStatus = event['status_text'] ?? '';
          notifyListeners();
        } else if (evType == 'log') {
          _batchLogs.add(event['message'] ?? '');
          notifyListeners();
        } else if (evType == 'complete') {
          _batchOverallProgress = 1.0;
          _batchCurrentItemProgress = 1.0;
          _successMessage = 'Batch processing completed! (${event['success_count']} success, ${event['failed_count']} failed)';
          await refreshStatistics();
          await refreshHistory();
          notifyListeners();
        } else if (evType == 'error') {
          _errorMessage = event['message'] ?? 'Batch processing error';
          notifyListeners();
        }
      }
    } catch (e) {
      _errorMessage = 'Batch execution failed: $e';
    } finally {
      _isBatchProcessing = false;
      notifyListeners();
    }
  }

  Future<void> cancelBatchProcessing() async {
    try {
      await api.cancelProcessing();
      _isBatchProcessing = false;
      _batchLogs.add('>>> BATCH CANCELLED BY USER <<<');
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Error cancelling batch: $e';
      notifyListeners();
    }
  }

  Future<void> openOutputFolder() async {
    final folder = _settings.outputFolder;
    if (folder.isNotEmpty) {
      await api.openPath(folder, isFolder: true);
    }
  }

  Future<void> openFile(String path) async {
    await api.openPath(path, isFolder: false);
  }

  void dismissMessages() {
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();
  }

  // --- VIDEO UPSCALER ACTIONS ---

  Future<void> refreshVideoHistory() async {
    try {
      _videoHistory = await api.getVideoHistory();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> deleteVideoHistoryItem(String id) async {
    await api.deleteVideoHistoryItem(id);
    await refreshVideoHistory();
  }

  Future<void> clearVideoHistory() async {
    await api.clearVideoHistory();
    await refreshVideoHistory();
  }

  Future<void> browseSingleVideo() async {
    try {
      final path = await api.pickVideo();
      if (path != null && path.isNotEmpty) {
        await loadVideoFile(path);
      }
    } catch (e) {
      _errorMessage = 'Failed to select video: $e';
      notifyListeners();
    }
  }

  Future<void> loadVideoFile(String path) async {
    _selectedVideoPath = path;
    _upscaledVideoPath = null;
    _videoLogs.clear();
    _videoProgress = 0.0;
    _videoStage = 'Inspecting video...';
    _videoProcessedFrames = 0;
    _videoTotalFrames = 0;
    _videoFps = 0.0;
    _videoEtaSeconds = null;
    notifyListeners();

    try {
      _selectedVideoMeta = await api.getVideoInfo(path);
      _videoStage = 'Ready';
      if (_videoOptions.outputFolder.isEmpty) {
        _videoOptions.outputFolder = _settings.outputFolder;
      }
      _videoOptions.mode = _engineStatus.vulkanReady ? _settings.mode : 'cpu_only';
      _videoOptions.tile = _settings.tile > 0 ? _settings.tile : _engineStatus.recommendedTile;
    } catch (e) {
      _errorMessage = 'Could not read video metadata: $e';
      _selectedVideoMeta = null;
      _videoStage = 'Invalid video';
    }
    notifyListeners();
  }

  void updateVideoOptions(void Function(VideoUpscaleOptions opts) updater) {
    updater(_videoOptions);
    notifyListeners();
  }

  Future<void> pickVideoOutputFolder() async {
    try {
      final folder = await api.pickFolder();
      if (folder != null && folder.isNotEmpty) {
        _videoOptions.outputFolder = folder;
        notifyListeners();
      }
    } catch (e) {
      _errorMessage = 'Failed to select output folder: $e';
      notifyListeners();
    }
  }

  Future<void> startSingleVideoUpscale() async {
    if (_selectedVideoPath == null || _isVideoUpscaling) return;

    _isVideoUpscaling = true;
    _videoProgress = 0.0;
    _videoStage = 'Initializing...';
    _videoProcessedFrames = 0;
    _videoTotalFrames = _selectedVideoMeta?.frameCount ?? 0;
    _videoFps = 0.0;
    _videoEtaSeconds = null;
    _upscaledVideoPath = null;
    _videoLogs.clear();
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final stream = api.streamSingleVideoUpscale(_selectedVideoPath!, _videoOptions);
      await for (final event in stream) {
        final evType = event['event'];
        if (evType == 'progress') {
          _videoStage = event['stage'] ?? 'Processing';
          _videoProcessedFrames = event['processed_frames'] ?? 0;
          _videoTotalFrames = event['total_frames'] ?? _videoTotalFrames;
          _videoProgress = ((event['percentage'] as num?)?.toDouble() ?? 0.0) / 100.0;
          _videoFps = (event['fps'] as num?)?.toDouble() ?? 0.0;
          _videoEtaSeconds = (event['eta_seconds'] as num?)?.toDouble();
          notifyListeners();
        } else if (evType == 'log') {
          _videoLogs.add(event['message'] ?? '');
          notifyListeners();
        } else if (evType == 'complete') {
          _upscaledVideoPath = event['output_path'];
          _videoProgress = 1.0;
          _videoStage = 'Completed';
          _successMessage = 'Video upscaled successfully: ${event['output_name']}';
          await refreshVideoHistory();
          notifyListeners();
        } else if (evType == 'error') {
          _errorMessage = event['message'] ?? 'Video processing error';
          _videoStage = 'Failed';
          notifyListeners();
        }
      }
    } catch (e) {
      _errorMessage = 'Video processing failed: $e';
      _videoStage = 'Failed';
    } finally {
      _isVideoUpscaling = false;
      notifyListeners();
    }
  }

  Future<void> cancelVideoUpscale() async {
    try {
      await api.cancelVideoProcessing();
      _isVideoUpscaling = false;
      _videoStage = 'Cancelled';
      _videoLogs.add('>>> VIDEO PROCESSING CANCELLED BY USER <<<');
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Error cancelling video upscale: $e';
      notifyListeners();
    }
  }

  // --- BATCH VIDEO ACTIONS ---

  Future<void> selectBatchVideoFiles() async {
    try {
      final files = await api.pickMultipleVideos();
      if (files.isNotEmpty) {
        _batchVideoFiles = files;
        _batchVideoFolder = null;
        for (final f in files) {
          _batchVideoStatuses[f] = 'Queued';
        }
        notifyListeners();
      }
    } catch (e) {
      _errorMessage = 'Failed to select videos: $e';
      notifyListeners();
    }
  }

  Future<void> selectBatchVideoFolder() async {
    try {
      final folder = await api.pickFolder();
      if (folder != null && folder.isNotEmpty) {
        _batchVideoFolder = folder;
        _batchVideoFiles = [];
        _batchVideoStatuses.clear();
        notifyListeners();
      }
    } catch (e) {
      _errorMessage = 'Failed to select video folder: $e';
      notifyListeners();
    }
  }

  void clearBatchVideos() {
    _batchVideoFiles = [];
    _batchVideoFolder = null;
    _batchVideoStatuses.clear();
    _batchVideoLogs.clear();
    notifyListeners();
  }

  void removeBatchVideoFile(String path) {
    _batchVideoFiles.remove(path);
    _batchVideoStatuses.remove(path);
    notifyListeners();
  }

  Future<void> startBatchVideoProcessing() async {
    if ((_batchVideoFiles.isEmpty && _batchVideoFolder == null) || _isBatchVideoProcessing) return;

    _isBatchVideoProcessing = true;
    _batchVideoOverallProgress = 0.0;
    _batchVideoCurrentItemProgress = 0.0;
    _batchVideoSuccessCount = 0;
    _batchVideoFailedCount = 0;
    _batchVideoLogs.clear();
    _errorMessage = null;
    _successMessage = null;
    notifyListeners();

    try {
      final stream = api.streamBatchVideoUpscale(
        filePaths: _batchVideoFiles.isNotEmpty ? _batchVideoFiles : null,
        folderPath: _batchVideoFolder,
        options: _videoOptions,
      );
      await for (final event in stream) {
        final evType = event['event'];
        if (evType == 'batch_progress') {
          _batchVideoOverallProgress = ((event['percentage'] as num?)?.toDouble() ?? 0.0) / 100.0;
          _batchVideoCurrentIndex = event['current_index'] ?? 0;
          _batchVideoTotalFiles = event['total_files'] ?? 0;
          _batchVideoSuccessCount = event['success_count'] ?? 0;
          _batchVideoFailedCount = event['failed_count'] ?? 0;
          _batchVideoCurrentFilename = event['current_filename'] ?? '';
          notifyListeners();
        } else if (evType == 'item_progress') {
          _batchVideoCurrentItemProgress = ((event['percentage'] as num?)?.toDouble() ?? 0.0) / 100.0;
          _batchVideoCurrentStage = event['stage'] ?? '';
          final fname = event['filename'] ?? '';
          if (fname.isNotEmpty) {
            _batchVideoStatuses[fname] = _batchVideoCurrentStage;
          }
          notifyListeners();
        } else if (evType == 'log') {
          _batchVideoLogs.add(event['message'] ?? '');
          notifyListeners();
        } else if (evType == 'complete') {
          _batchVideoOverallProgress = 1.0;
          _batchVideoCurrentItemProgress = 1.0;
          _successMessage = 'Batch video upscaling completed (${event['success']} success, ${event['failed']} failed)';
          await refreshVideoHistory();
          notifyListeners();
        } else if (evType == 'error') {
          _errorMessage = event['message'] ?? 'Batch video error';
          notifyListeners();
        }
      }
    } catch (e) {
      _errorMessage = 'Batch video execution failed: $e';
    } finally {
      _isBatchVideoProcessing = false;
      notifyListeners();
    }
  }

  Future<void> cancelBatchVideoProcessing() async {
    try {
      await api.cancelVideoProcessing();
      _isBatchVideoProcessing = false;
      _batchVideoLogs.add('>>> BATCH VIDEO CANCELLED BY USER <<<');
      notifyListeners();
    } catch (e) {
      _errorMessage = 'Error cancelling batch video: $e';
      notifyListeners();
    }
  }
}
