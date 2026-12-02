class EngineStatus {
  final bool engineInstalled;
  final String enginePath;
  final String modelsDir;
  final List<String> availableModels;
  final List<VulkanDevice> vulkanDevices;
  final bool vulkanReady;
  final String primaryGpu;
  final bool ffmpegAvailable;
  final String ffmpegVersion;
  final int recommendedTile;
  final int recommendedVideoBatchSize;
  final String accelerationStatus;
  final Map<String, dynamic> cpuInfo;
  final Map<String, dynamic> memoryInfo;
  final Map<String, dynamic> resources;

  EngineStatus({
    required this.engineInstalled,
    required this.enginePath,
    required this.modelsDir,
    required this.availableModels,
    required this.vulkanDevices,
    required this.vulkanReady,
    required this.primaryGpu,
    this.ffmpegAvailable = false,
    this.ffmpegVersion = '',
    this.recommendedTile = 128,
    this.recommendedVideoBatchSize = 8,
    this.accelerationStatus = 'Checking...',
    this.cpuInfo = const {},
    this.memoryInfo = const {},
    this.resources = const {},
  });

  factory EngineStatus.fromJson(Map<String, dynamic> json) {
    var rawDevs = json['vulkan_devices'] as List? ?? [];
    return EngineStatus(
      engineInstalled: json['engine_installed'] ?? false,
      enginePath: json['engine_path'] ?? '',
      modelsDir: json['models_dir'] ?? '',
      availableModels: List<String>.from(json['available_models'] ?? []),
      vulkanDevices: rawDevs.map((d) => VulkanDevice.fromJson(d)).toList(),
      vulkanReady: json['vulkan_ready'] ?? false,
      primaryGpu: json['primary_gpu'] ?? 'Unknown GPU',
      ffmpegAvailable: json['ffmpeg_available'] ?? false,
      ffmpegVersion: json['ffmpeg_version'] ?? '',
      recommendedTile: json['recommended_tile'] ?? 128,
      recommendedVideoBatchSize: json['recommended_video_batch_size'] ?? 8,
      accelerationStatus: json['acceleration_status'] ?? 'Unknown',
      cpuInfo: Map<String, dynamic>.from(json['cpu_info'] ?? {}),
      memoryInfo: Map<String, dynamic>.from(json['memory_info'] ?? {}),
      resources: Map<String, dynamic>.from(json['resources'] ?? {}),
    );
  }

  factory EngineStatus.initial() {
    return EngineStatus(
      engineInstalled: false,
      enginePath: '',
      modelsDir: '',
      availableModels: [],
      vulkanDevices: [],
      vulkanReady: false,
      primaryGpu: 'Checking...',
    );
  }
}

class VulkanDevice {
  final int id;
  final String name;
  final String type;
  final bool vulkan;

  VulkanDevice({
    required this.id,
    required this.name,
    required this.type,
    required this.vulkan,
  });

  factory VulkanDevice.fromJson(Map<String, dynamic> json) {
    return VulkanDevice(
      id: json['id'] ?? 0,
      name: json['name'] ?? 'GPU Device',
      type: json['type'] ?? 'GPU',
      vulkan: json['vulkan'] ?? true,
    );
  }
}

class AppStatistics {
  final int totalProcessed;
  final int successful;
  final int failed;
  final int totalOutputBytes;
  final List<HistoryRecord> recentActivity;

  AppStatistics({
    required this.totalProcessed,
    required this.successful,
    required this.failed,
    required this.totalOutputBytes,
    required this.recentActivity,
  });

  factory AppStatistics.fromJson(Map<String, dynamic> json) {
    var recents = json['recent_activity'] as List? ?? [];
    return AppStatistics(
      totalProcessed: json['total_processed'] ?? 0,
      successful: json['successful'] ?? 0,
      failed: json['failed'] ?? 0,
      totalOutputBytes: json['total_output_bytes'] ?? 0,
      recentActivity: recents.map((r) => HistoryRecord.fromJson(r)).toList(),
    );
  }

  factory AppStatistics.zero() {
    return AppStatistics(
      totalProcessed: 0,
      successful: 0,
      failed: 0,
      totalOutputBytes: 0,
      recentActivity: [],
    );
  }

  String get formattedTotalSize {
    if (totalOutputBytes < 1024) return '$totalOutputBytes B';
    if (totalOutputBytes < 1024 * 1024) return '${(totalOutputBytes / 1024).toStringAsFixed(1)} KB';
    if (totalOutputBytes < 1024 * 1024 * 1024) return '${(totalOutputBytes / (1024 * 1024)).toStringAsFixed(1)} MB';
    return '${(totalOutputBytes / (1024 * 1024 * 1024)).toStringAsFixed(2)} GB';
  }
}

class HistoryRecord {
  final String id;
  final String originalName;
  final String outputName;
  final String originalPath;
  final String outputPath;
  final String originalDims;
  final String outputDims;
  final String model;
  final String scale;
  final String mode;
  final String status;
  final String errorMessage;
  final double durationSeconds;
  final int outputSizeBytes;
  final String outputSizeFormatted;
  final String timestamp;

  HistoryRecord({
    required this.id,
    required this.originalName,
    required this.outputName,
    required this.originalPath,
    required this.outputPath,
    required this.originalDims,
    required this.outputDims,
    required this.model,
    required this.scale,
    required this.mode,
    required this.status,
    required this.errorMessage,
    required this.durationSeconds,
    required this.outputSizeBytes,
    required this.outputSizeFormatted,
    required this.timestamp,
  });

  factory HistoryRecord.fromJson(Map<String, dynamic> json) {
    return HistoryRecord(
      id: json['id'] ?? '',
      originalName: json['original_name'] ?? '',
      outputName: json['output_name'] ?? '',
      originalPath: json['original_path'] ?? '',
      outputPath: json['output_path'] ?? '',
      originalDims: json['original_dims'] ?? '',
      outputDims: json['output_dims'] ?? '',
      model: json['model'] ?? '',
      scale: json['scale'] ?? '',
      mode: json['mode'] ?? '',
      status: json['status'] ?? 'unknown',
      errorMessage: json['error_message'] ?? '',
      durationSeconds: (json['duration_seconds'] as num?)?.toDouble() ?? 0.0,
      outputSizeBytes: json['output_size_bytes'] ?? 0,
      outputSizeFormatted: json['output_size_formatted'] ?? '',
      timestamp: json['timestamp'] ?? '',
    );
  }
}

class ProcessingSettings {
  String inputFolder;
  String outputFolder;
  String mode;          // 'hybrid' or 'cpu_only'
  String model;         // 'realesrgan-x4plus', etc.
  int scale;            // 2 or 4
  int tile;             // 64, 128, 256
  int gpuId;
  int quality;          // 70 - 100
  bool safeMetadata;
  String theme;
  String resourceProfile;
  bool lowResourceMode;
  String cpuPreference;

  ProcessingSettings({
    this.inputFolder = '',
    this.outputFolder = '',
    this.mode = 'hybrid',
    this.model = 'realesrgan-x4plus',
    this.scale = 2,
    this.tile = 128,
    this.gpuId = 0,
    this.quality = 95,
    this.safeMetadata = true,
    this.theme = 'light',
    this.resourceProfile = 'auto',
    this.lowResourceMode = false,
    this.cpuPreference = 'balanced',
  });

  factory ProcessingSettings.fromJson(Map<String, dynamic> json) {
    return ProcessingSettings(
      inputFolder: json['input_folder'] ?? '',
      outputFolder: json['output_folder'] ?? '',
      mode: json['mode'] ?? 'hybrid',
      model: json['model'] ?? 'realesrgan-x4plus',
      scale: json['scale'] ?? 2,
      tile: json['tile'] ?? 128,
      gpuId: json['gpu_id'] ?? 0,
      quality: json['quality'] ?? 95,
      safeMetadata: json['safe_metadata'] ?? true,
      theme: json['theme'] ?? 'light',
      resourceProfile: json['resource_profile'] ?? 'auto',
      lowResourceMode: json['low_resource_mode'] ?? false,
      cpuPreference: json['cpu_preference'] ?? 'balanced',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'input_folder': inputFolder,
      'output_folder': outputFolder,
      'mode': mode,
      'model': model,
      'scale': scale,
      'tile': tile,
      'gpu_id': gpuId,
      'quality': quality,
      'safe_metadata': safeMetadata,
      'theme': theme,
      'resource_profile': resourceProfile,
      'low_resource_mode': lowResourceMode,
      'cpu_preference': cpuPreference,
    };
  }

  ProcessingSettings copyWith({
    String? inputFolder,
    String? outputFolder,
    String? mode,
    String? model,
    int? scale,
    int? tile,
    int? gpuId,
    int? quality,
    bool? safeMetadata,
    String? theme,
    String? resourceProfile,
    bool? lowResourceMode,
    String? cpuPreference,
  }) {
    return ProcessingSettings(
      inputFolder: inputFolder ?? this.inputFolder,
      outputFolder: outputFolder ?? this.outputFolder,
      mode: mode ?? this.mode,
      model: model ?? this.model,
      scale: scale ?? this.scale,
      tile: tile ?? this.tile,
      gpuId: gpuId ?? this.gpuId,
      quality: quality ?? this.quality,
      safeMetadata: safeMetadata ?? this.safeMetadata,
      theme: theme ?? this.theme,
      resourceProfile: resourceProfile ?? this.resourceProfile,
      lowResourceMode: lowResourceMode ?? this.lowResourceMode,
      cpuPreference: cpuPreference ?? this.cpuPreference,
    );
  }
}

class ImageMetadata {
  final String path;
  final String filename;
  final int width;
  final int height;
  final double megapixels;
  final int sizeBytes;
  final String sizeFormatted;
  final String format;
  final String mode;

  ImageMetadata({
    required this.path,
    required this.filename,
    required this.width,
    required this.height,
    required this.megapixels,
    required this.sizeBytes,
    required this.sizeFormatted,
    required this.format,
    required this.mode,
  });

  factory ImageMetadata.fromJson(Map<String, dynamic> json) {
    return ImageMetadata(
      path: json['path'] ?? '',
      filename: json['filename'] ?? '',
      width: json['width'] ?? 0,
      height: json['height'] ?? 0,
      megapixels: (json['megapixels'] as num?)?.toDouble() ?? 0.0,
      sizeBytes: json['size_bytes'] ?? 0,
      sizeFormatted: json['size_formatted'] ?? '',
      format: json['format'] ?? '',
      mode: json['mode'] ?? '',
    );
  }
}

class AIModelInfo {
  final String id;
  final String name;
  final String description;
  final int scale;
  final String type;
  final bool installed;

  AIModelInfo({
    required this.id,
    required this.name,
    required this.description,
    required this.scale,
    required this.type,
    required this.installed,
  });

  factory AIModelInfo.fromJson(Map<String, dynamic> json) {
    return AIModelInfo(
      id: json['id'] ?? '',
      name: json['name'] ?? '',
      description: json['description'] ?? '',
      scale: json['scale'] ?? 4,
      type: json['type'] ?? 'general',
      installed: json['installed'] ?? false,
    );
  }
}

class VideoMetadata {
  final String path;
  final String filename;
  final String format;
  final int width;
  final int height;
  final String resolution;
  final String aspectRatio;
  final double durationSeconds;
  final String durationFormatted;
  final double fps;
  final bool isVfr;
  final int frameCount;
  final String videoCodec;
  final String pixelFormat;
  final int bitrateKbps;
  final bool hasAudio;
  final String audioCodec;
  final int audioSampleRate;
  final int audioChannels;
  final int sizeBytes;
  final String sizeFormatted;

  VideoMetadata({
    required this.path,
    required this.filename,
    required this.format,
    required this.width,
    required this.height,
    required this.resolution,
    required this.aspectRatio,
    required this.durationSeconds,
    required this.durationFormatted,
    required this.fps,
    required this.isVfr,
    required this.frameCount,
    required this.videoCodec,
    required this.pixelFormat,
    required this.bitrateKbps,
    required this.hasAudio,
    required this.audioCodec,
    required this.audioSampleRate,
    required this.audioChannels,
    required this.sizeBytes,
    required this.sizeFormatted,
  });

  factory VideoMetadata.fromJson(Map<String, dynamic> json) {
    return VideoMetadata(
      path: json['path'] ?? '',
      filename: json['filename'] ?? '',
      format: json['format'] ?? '',
      width: json['width'] ?? 0,
      height: json['height'] ?? 0,
      resolution: json['resolution'] ?? '0x0',
      aspectRatio: json['aspect_ratio'] ?? '16:9',
      durationSeconds: (json['duration_seconds'] as num?)?.toDouble() ?? 0.0,
      durationFormatted: json['duration_formatted'] ?? '00:00',
      fps: (json['fps'] as num?)?.toDouble() ?? 0.0,
      isVfr: json['is_vfr'] ?? false,
      frameCount: json['frame_count'] ?? 0,
      videoCodec: json['video_codec'] ?? 'UNKNOWN',
      pixelFormat: json['pixel_format'] ?? 'yuv420p',
      bitrateKbps: json['bitrate_kbps'] ?? 0,
      hasAudio: json['has_audio'] ?? false,
      audioCodec: json['audio_codec'] ?? 'None',
      audioSampleRate: json['audio_sample_rate'] ?? 0,
      audioChannels: json['audio_channels'] ?? 0,
      sizeBytes: json['size_bytes'] ?? 0,
      sizeFormatted: json['size_formatted'] ?? '0 B',
    );
  }
}

class VideoHistoryRecord {
  final String id;
  final String originalName;
  final String outputName;
  final String originalPath;
  final String outputPath;
  final String originalDims;
  final String outputDims;
  final double durationSeconds;
  final String durationFormatted;
  final double fps;
  final String model;
  final String scale;
  final String codec;
  final String mode;
  final String status;
  final String errorMessage;
  final double processingDurationSeconds;
  final int outputSizeBytes;
  final String outputSizeFormatted;
  final int processedFrames;
  final String timestamp;

  VideoHistoryRecord({
    required this.id,
    required this.originalName,
    required this.outputName,
    required this.originalPath,
    required this.outputPath,
    required this.originalDims,
    required this.outputDims,
    required this.durationSeconds,
    required this.durationFormatted,
    required this.fps,
    required this.model,
    required this.scale,
    required this.codec,
    required this.mode,
    required this.status,
    required this.errorMessage,
    required this.processingDurationSeconds,
    required this.outputSizeBytes,
    required this.outputSizeFormatted,
    required this.processedFrames,
    required this.timestamp,
  });

  factory VideoHistoryRecord.fromJson(Map<String, dynamic> json) {
    return VideoHistoryRecord(
      id: json['id'] ?? '',
      originalName: json['original_name'] ?? '',
      outputName: json['output_name'] ?? '',
      originalPath: json['original_path'] ?? '',
      outputPath: json['output_path'] ?? '',
      originalDims: json['original_dims'] ?? '',
      outputDims: json['output_dims'] ?? '',
      durationSeconds: (json['duration_seconds'] as num?)?.toDouble() ?? 0.0,
      durationFormatted: json['duration_formatted'] ?? '00:00',
      fps: (json['fps'] as num?)?.toDouble() ?? 0.0,
      model: json['model'] ?? '',
      scale: json['scale'] ?? '2x',
      codec: json['codec'] ?? 'H264',
      mode: json['mode'] ?? 'hybrid',
      status: json['status'] ?? 'success',
      errorMessage: json['error_message'] ?? '',
      processingDurationSeconds: (json['processing_duration_seconds'] as num?)?.toDouble() ?? 0.0,
      outputSizeBytes: json['output_size_bytes'] ?? 0,
      outputSizeFormatted: json['output_size_formatted'] ?? '0 B',
      processedFrames: json['processed_frames'] ?? 0,
      timestamp: json['timestamp'] ?? '',
    );
  }
}

class VideoUpscaleOptions {
  String model;
  int scale;
  String targetResolution; // original, 720p, 1080p, 1440p, 4k
  String mode; // hybrid, cpu_only
  int tile;
  int gpuId;
  double aiStrength; // 0..100
  double noiseReduction; // 0..100
  double sharpening; // 0..100
  bool deblocking;
  String frameQuality; // fast, balanced, high
  double outputFps; // 0 = original, 24, 30, 60
  String outputFormat; // mp4_h264, mp4_h265, mkv
  String qualityPreset; // lossless, high, balanced, compact
  String speedPreset; // fast, medium, slow
  int customBitrateKbps; // 0 = auto CRF
  String audioMode; // copy, aac, none
  String outputFolder;
  String outputFilename;

  VideoUpscaleOptions({
    this.model = 'realesrgan-x4plus',
    this.scale = 2,
    this.targetResolution = '1080p',
    this.mode = 'hybrid',
    this.tile = 128,
    this.gpuId = 0,
    this.aiStrength = 100.0,
    this.noiseReduction = 0.0,
    this.sharpening = 0.0,
    this.deblocking = false,
    this.frameQuality = 'balanced',
    this.outputFps = 0.0,
    this.outputFormat = 'mp4_h264',
    this.qualityPreset = 'high',
    this.speedPreset = 'medium',
    this.customBitrateKbps = 0,
    this.audioMode = 'copy',
    this.outputFolder = '',
    this.outputFilename = '',
  });

  Map<String, dynamic> toJson() {
    String fmt = 'mp4';
    String codec = 'h264';
    if (outputFormat == 'mp4_h265') {
      fmt = 'mp4';
      codec = 'h265';
    } else if (outputFormat == 'mkv') {
      fmt = 'mkv';
      codec = 'h264';
    }
    return {
      'model': model,
      'scale': scale,
      'target_resolution': targetResolution,
      'mode': mode,
      'tile': tile,
      'gpu_id': gpuId,
      'ai_strength': aiStrength,
      'noise_reduction': noiseReduction,
      'sharpening': sharpening,
      'deblocking': deblocking,
      'frame_quality': frameQuality,
      'output_fps': outputFps,
      'output_format': fmt,
      'codec': codec,
      'quality_preset': qualityPreset,
      'speed_preset': speedPreset,
      'custom_bitrate_kbps': customBitrateKbps,
      'audio_mode': audioMode,
      if (outputFolder.isNotEmpty) 'output_folder': outputFolder,
      if (outputFilename.isNotEmpty) 'output_filename': outputFilename,
    };
  }
}
