import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'providers/app_state.dart';
import 'theme/app_theme.dart';
import 'widgets/app_sidebar.dart';
import 'widgets/app_header.dart';
import 'views/upscaler_workspace_view.dart';
import 'views/video_upscaler_view.dart';
import 'views/batch_processing_view.dart';
import 'views/history_view.dart';
import 'views/models_view.dart';
import 'views/settings_view.dart';
import 'views/about_view.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => AppState()..initialize()),
      ],
      child: const AdobeStockUpscalerApp(),
    ),
  );
}

class AdobeStockUpscalerApp extends StatelessWidget {
  const AdobeStockUpscalerApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'IMAGINE — AI Image & Video Upscaler',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      home: const MainShell(),
    );
  }
}

class MainShell extends StatelessWidget {
  const MainShell({super.key});

  final List<String> _titles = const [
    'Image Upscaler',
    'Video Upscaler',
    'Batch Processing Queue',
    'Processing History & Audit',
    'AI Models & Acceleration',
    'Application Settings',
    'About IMAGINE',
  ];

  final List<String> _subtitles = const [
    'Enhance photos & artwork with Real-ESRGAN NCNN Vulkan',
    'Frame-by-frame AI video upscaling with FFmpeg & audio sync',
    'Sequential GPU-safe queue for multiple images or videos',
    'Audit trail of upscaled outputs, codecs, and resolutions',
    'Detected hardware capabilities and installed neural weights',
    'Resource profiles, low-end optimization, and export defaults',
    'IMAGINE Creative Studio specifications and environment info',
  ];

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final idx = state.currentIndex.clamp(0, _titles.length - 1);

    return Scaffold(
      body: Row(
        children: [
          const AppSidebar(),
          Expanded(
            child: Column(
              children: [
                AppHeader(
                  title: _titles[idx],
                  subtitle: _subtitles[idx],
                ),
                Expanded(
                  child: IndexedStack(
                    index: idx,
                    children: const [
                      UpscalerWorkspaceView(),
                      VideoUpscalerView(),
                      BatchProcessingView(),
                      HistoryView(),
                      ModelsView(),
                      SettingsView(),
                      AboutView(),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
