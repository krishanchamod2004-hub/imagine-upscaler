import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/app_models.dart';

class ApiService {
  final String baseUrl;
  http.Client _client = http.Client();

  ApiService({String? baseUrl}) : baseUrl = baseUrl ?? _resolveBaseUrl();

  static String _resolveBaseUrl() {
    try {
      final origin = Uri.base.origin;
      if (origin.isNotEmpty && origin != 'null' && !origin.startsWith('file:')) {
        return origin;
      }
    } catch (_) {}
    return 'http://127.0.0.1:8088';
  }

  // Helper for GET requests
  Future<Map<String, dynamic>> _get(String path, [Map<String, String>? queryParams]) async {
    final uri = Uri.parse('$baseUrl$path').replace(queryParameters: queryParams);
    final response = await _client.get(uri).timeout(const Duration(seconds: 15));
    if (response.statusCode == 200) {
      return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } else {
      throw Exception('API error $path: ${response.statusCode} - ${response.body}');
    }
  }

  // Helper for POST requests
  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body, {Duration? timeout}) async {
    final uri = Uri.parse('$baseUrl$path');
    final response = await _client.post(
      uri,
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    ).timeout(timeout ?? const Duration(seconds: 25));
    if (response.statusCode == 200) {
      return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } else {
      throw Exception('API error $path: ${response.statusCode} - ${response.body}');
    }
  }

  Future<EngineStatus> getStatus() async {
    final data = await _get('/api/status');
    return EngineStatus.fromJson(data);
  }

  Future<AppStatistics> getStats() async {
    final data = await _get('/api/stats');
    return AppStatistics.fromJson(data);
  }

  Future<List<HistoryRecord>> getHistory() async {
    final uri = Uri.parse('$baseUrl/api/history');
    final response = await _client.get(uri);
    if (response.statusCode == 200) {
      final list = jsonDecode(utf8.decode(response.bodyBytes)) as List;
      return list.map((item) => HistoryRecord.fromJson(item)).toList();
    }
    return [];
  }

  Future<bool> deleteHistoryItem(String id) async {
    final res = await _post('/api/history/delete', {'id': id});
    return res['success'] == true;
  }

  Future<bool> clearHistory() async {
    final res = await _post('/api/history/clear', {});
    return res['success'] == true;
  }

  Future<ProcessingSettings> getSettings() async {
    final data = await _get('/api/settings');
    return ProcessingSettings.fromJson(data);
  }

  Future<bool> saveSettings(ProcessingSettings settings) async {
    final res = await _post('/api/settings', settings.toJson());
    return res['success'] == true;
  }

  Future<ProcessingSettings> resetSettings() async {
    final res = await _post('/api/settings/reset', {});
    return ProcessingSettings.fromJson(res['settings']);
  }

  Future<List<AIModelInfo>> getModelsInfo() async {
    final data = await _get('/api/models');
    final rawList = data['models'] as List? ?? [];
    return rawList.map((m) => AIModelInfo.fromJson(m)).toList();
  }

  Future<ImageMetadata> getImageInfo(String path) async {
    final data = await _get('/api/image-info', {'path': path});
    return ImageMetadata.fromJson(data);
  }

  Future<String?> pickFile() async {
    final res = await _post('/api/dialog/file', {}, timeout: const Duration(minutes: 5));
    return res['file'] as String?;
  }

  Future<List<String>> pickMultipleFiles() async {
    final res = await _post('/api/dialog/files', {}, timeout: const Duration(minutes: 5));
    final list = res['files'] as List? ?? [];
    return list.cast<String>();
  }

  Future<String?> pickFolder() async {
    final res = await _post('/api/dialog/folder', {}, timeout: const Duration(minutes: 5));
    return res['folder'] as String?;
  }

  Future<void> openPath(String path, {bool isFolder = false}) async {
    await _post('/api/system/open-path', {'path': path, 'is_folder': isFolder});
  }

  Future<void> cancelProcessing() async {
    await _post('/api/upscale/cancel', {});
  }

  String getPreviewUrl(String path, {int maxDim = 0}) {
    final enc = Uri.encodeComponent(path);
    if (maxDim > 0) {
      return '$baseUrl/api/preview?path=$enc&max_dim=$maxDim';
    }
    return '$baseUrl/api/preview?path=$enc';
  }

  // Stream single image upscale progress and result
  Stream<Map<String, dynamic>> streamSingleUpscale(String inputPath, ProcessingSettings settings) async* {
    final request = http.Request('POST', Uri.parse('$baseUrl/api/upscale/single'));
    request.headers['Content-Type'] = 'application/json';
    request.body = jsonEncode({
      'input_path': inputPath,
      'options': {
        'output_folder': settings.outputFolder,
        'mode': settings.mode,
        'model': settings.model,
        'scale': settings.scale,
        'tile': settings.tile,
        'gpu_id': settings.gpuId,
        'quality': settings.quality,
        'safe_metadata': settings.safeMetadata,
      }
    });

    final response = await _client.send(request);
    if (response.statusCode != 200) {
      throw Exception('Failed to start upscale: ${response.statusCode}');
    }

    String currentEvent = 'message';
    await for (final line in response.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (line.startsWith('event: ')) {
        currentEvent = line.substring(7).trim();
      } else if (line.startsWith('data: ')) {
        final dataStr = line.substring(6).trim();
        if (dataStr.isNotEmpty) {
          try {
            final data = jsonDecode(dataStr) as Map<String, dynamic>;
            data['event'] = currentEvent;
            yield data;
          } catch (_) {}
        }
      }
    }
  }

  // Stream batch processing progress and result
  Stream<Map<String, dynamic>> streamBatchUpscale({
    List<String>? filePaths,
    String? folderPath,
    required ProcessingSettings settings,
  }) async* {
    final request = http.Request('POST', Uri.parse('$baseUrl/api/upscale/batch'));
    request.headers['Content-Type'] = 'application/json';
    request.body = jsonEncode({
      if (filePaths != null) 'file_paths': filePaths,
      if (folderPath != null) 'folder_path': folderPath,
      'options': {
        'output_folder': settings.outputFolder,
        'mode': settings.mode,
        'model': settings.model,
        'scale': settings.scale,
        'tile': settings.tile,
        'gpu_id': settings.gpuId,
        'quality': settings.quality,
        'safe_metadata': settings.safeMetadata,
      }
    });

    final response = await _client.send(request);
    if (response.statusCode != 200) {
      throw Exception('Failed to start batch upscale: ${response.statusCode}');
    }

    String currentEvent = 'message';
    await for (final line in response.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (line.startsWith('event: ')) {
        currentEvent = line.substring(7).trim();
      } else if (line.startsWith('data: ')) {
        final dataStr = line.substring(6).trim();
        if (dataStr.isNotEmpty) {
          try {
            final data = jsonDecode(dataStr) as Map<String, dynamic>;
            data['event'] = currentEvent;
            yield data;
          } catch (_) {}
        }
      }
    }
  }

  // --- VIDEO ENDPOINTS ---

  Future<String?> pickVideo() async {
    final res = await _post('/api/dialog/video', {}, timeout: const Duration(minutes: 5));
    return res['file'] as String?;
  }

  Future<List<String>> pickMultipleVideos() async {
    final res = await _post('/api/dialog/videos', {}, timeout: const Duration(minutes: 5));
    final list = res['files'] as List? ?? [];
    return list.cast<String>();
  }

  Future<VideoMetadata> getVideoInfo(String path) async {
    final data = await _get('/api/video-info', {'path': path});
    return VideoMetadata.fromJson(data);
  }

  String getVideoPreviewUrl(String path) {
    final enc = Uri.encodeComponent(path);
    return '$baseUrl/api/video-preview?path=$enc';
  }

  String getVideoFrameUrl(String path, double timeSec, {int maxDim = 1280}) {
    final enc = Uri.encodeComponent(path);
    return '$baseUrl/api/video-frame?path=$enc&time=${timeSec.toStringAsFixed(3)}&max_dim=$maxDim';
  }

  Future<List<VideoHistoryRecord>> getVideoHistory() async {
    final uri = Uri.parse('$baseUrl/api/video/history');
    final response = await _client.get(uri);
    if (response.statusCode == 200) {
      final list = jsonDecode(utf8.decode(response.bodyBytes)) as List;
      return list.map((item) => VideoHistoryRecord.fromJson(item)).toList();
    }
    return [];
  }

  Future<bool> deleteVideoHistoryItem(String id) async {
    final res = await _post('/api/video/history/delete', {'id': id});
    return res['success'] == true;
  }

  Future<bool> clearVideoHistory() async {
    final res = await _post('/api/video/history/clear', {});
    return res['success'] == true;
  }

  Future<void> cancelVideoProcessing() async {
    await _post('/api/video/upscale/cancel', {});
  }

  Stream<Map<String, dynamic>> streamSingleVideoUpscale(
    String inputPath,
    VideoUpscaleOptions options,
  ) async* {
    final request = http.Request('POST', Uri.parse('$baseUrl/api/video/upscale/single'));
    request.headers['Content-Type'] = 'application/json';
    request.body = jsonEncode({
      'input_path': inputPath,
      'options': options.toJson(),
    });

    final response = await _client.send(request);
    if (response.statusCode != 200) {
      throw Exception('Failed to start video upscale: ${response.statusCode}');
    }

    String currentEvent = 'message';
    await for (final line in response.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (line.startsWith('event: ')) {
        currentEvent = line.substring(7).trim();
      } else if (line.startsWith('data: ')) {
        final dataStr = line.substring(6).trim();
        if (dataStr.isNotEmpty) {
          try {
            final data = jsonDecode(dataStr) as Map<String, dynamic>;
            data['event'] = currentEvent;
            yield data;
          } catch (_) {}
        }
      }
    }
  }

  Stream<Map<String, dynamic>> streamBatchVideoUpscale({
    List<String>? filePaths,
    String? folderPath,
    required VideoUpscaleOptions options,
  }) async* {
    final request = http.Request('POST', Uri.parse('$baseUrl/api/video/upscale/batch'));
    request.headers['Content-Type'] = 'application/json';
    request.body = jsonEncode({
      if (filePaths != null) 'file_paths': filePaths,
      if (folderPath != null) 'folder_path': folderPath,
      'options': options.toJson(),
    });

    final response = await _client.send(request);
    if (response.statusCode != 200) {
      throw Exception('Failed to start batch video upscale: ${response.statusCode}');
    }

    String currentEvent = 'message';
    await for (final line in response.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (line.startsWith('event: ')) {
        currentEvent = line.substring(7).trim();
      } else if (line.startsWith('data: ')) {
        final dataStr = line.substring(6).trim();
        if (dataStr.isNotEmpty) {
          try {
            final data = jsonDecode(dataStr) as Map<String, dynamic>;
            data['event'] = currentEvent;
            yield data;
          } catch (_) {}
        }
      }
    }
  }
}
