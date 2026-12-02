import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';
import '../theme/typography.dart';
import '../providers/app_state.dart';
import '../widgets/gradient_button.dart';
import '../widgets/comparison_slider.dart';
import '../widgets/studio_widgets.dart';

class UpscalerWorkspaceView extends StatefulWidget {
  const UpscalerWorkspaceView({super.key});

  @override
  State<UpscalerWorkspaceView> createState() => _UpscalerWorkspaceViewState();
}

class _UpscalerWorkspaceViewState extends State<UpscalerWorkspaceView> {
  bool _showComparison = false;
  bool _showInspector = true;
  final TransformationController _zoomCtrl = TransformationController();
  double _currentZoom = 1.0;

  @override
  void dispose() {
    _zoomCtrl.dispose();
    super.dispose();
  }

  void _setZoom(double scale) {
    final clamped = scale.clamp(0.5, 4.0);
    setState(() {
      _currentZoom = clamped;
      _zoomCtrl.value = Matrix4.identity()..scale(clamped);
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final meta = state.selectedImageMeta;
    final settings = state.settings;
    final screenW = MediaQuery.of(context).size.width;
    final bool compactMode = screenW < 1120;

    final int targetW = meta != null ? meta.width * settings.scale : 0;
    final int targetH = meta != null ? meta.height * settings.scale : 0;
    final double targetMp = (targetW * targetH) / 1000000.0;

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.xl),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // LEFT / MAIN STUDIO WORKSPACE
          Expanded(
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Top Studio Toolbar
                  StudioPanel(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    child: Wrap(
                      spacing: 10,
                      runSpacing: 8,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      alignment: WrapAlignment.spaceBetween,
                      children: [
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            GradientButton(
                              text: 'Browse Image',
                              icon: Icons.add_photo_alternate_outlined,
                              height: 38,
                              onPressed: state.isUpscaling ? null : () => state.pickSingleImage(),
                            ),
                            if (state.selectedImagePath != null) ...[
                              const SizedBox(width: 8),
                              OutlinedButton.icon(
                                icon: const Icon(Icons.close, size: 15),
                                label: const Text('Clear'),
                                onPressed: state.isUpscaling
                                    ? null
                                    : () {
                                        _setZoom(1.0);
                                        setState(() => _showComparison = false);
                                        state.clearWorkspace();
                                      },
                              ),
                            ],
                          ],
                        ),
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (state.upscaledImagePath != null) ...[
                              StudioSegmentedControl<bool>(
                                value: _showComparison,
                                segments: const {false: 'Single', true: 'Before / After'},
                                onChanged: (v) => setState(() => _showComparison = v),
                              ),
                              const SizedBox(width: 8),
                            ],
                            if (state.selectedImagePath != null && !_showComparison) ...[
                              _zoomBtn(Icons.zoom_out, 'Zoom Out', () => _setZoom(_currentZoom - 0.25)),
                              Padding(
                                padding: const EdgeInsets.symmetric(horizontal: 4),
                                child: Text(
                                  '${(_currentZoom * 100).round()}%',
                                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                                ),
                              ),
                              _zoomBtn(Icons.zoom_in, 'Zoom In', () => _setZoom(_currentZoom + 0.25)),
                              const SizedBox(width: 4),
                              TextButton(
                                onPressed: () => _setZoom(1.0),
                                child: const Text('Fit', style: TextStyle(fontSize: 12)),
                              ),
                              TextButton(
                                onPressed: () => _setZoom(2.0),
                                child: const Text('200%', style: TextStyle(fontSize: 12)),
                              ),
                            ],
                            if (state.upscaledImagePath != null)
                              Tooltip(
                                message: 'Open Output File',
                                child: IconButton(
                                  icon: const Icon(Icons.open_in_new, size: 18, color: AppColors.primaryBlue),
                                  onPressed: () => state.openFile(state.upscaledImagePath!),
                                ),
                              ),
                            Tooltip(
                              message: _showInspector ? 'Hide Settings Panel' : 'Show Settings Panel',
                              child: IconButton(
                                icon: Icon(
                                  _showInspector ? Icons.view_sidebar : Icons.view_sidebar_outlined,
                                  size: 18,
                                  color: AppColors.primaryNavy,
                                ),
                                onPressed: () => setState(() => _showInspector = !_showInspector),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: AppSpacing.lg),

                  // Main Preview Canvas or Empty Dropzone
                  if (state.selectedImagePath == null)
                    _buildEmptyDropZone(state)
                  else
                    StudioPanel(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          if (_showComparison && state.upscaledImagePath != null)
                            ComparisonSlider(
                              key: ValueKey('${state.selectedImagePath}|${state.upscaledImagePath}'),
                              beforeImageUrl: state.api.getPreviewUrl(state.selectedImagePath!),
                              afterImageUrl: state.api.getPreviewUrl(state.upscaledImagePath!),
                              height: 460,
                            )
                          else
                            ClipRRect(
                              borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
                              child: Container(
                                height: 460,
                                width: double.infinity,
                                decoration: BoxDecoration(
                                  color: AppColors.previewSurface,
                                  border: Border.all(color: AppColors.border),
                                  borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
                                ),
                                child: CheckerboardBackground(
                                  child: InteractiveViewer(
                                    transformationController: _zoomCtrl,
                                    minScale: 0.5,
                                    maxScale: 4.0,
                                    onInteractionEnd: (_) {
                                      setState(() {
                                        _currentZoom = _zoomCtrl.value.getMaxScaleOnAxis();
                                      });
                                    },
                                    child: Image.network(
                                      state.api.getPreviewUrl(state.upscaledImagePath ?? state.selectedImagePath!),
                                      fit: BoxFit.contain,
                                      gaplessPlayback: true,
                                      loadingBuilder: (ctx, child, progress) {
                                        if (progress == null) return child;
                                        return const Center(
                                          child: Column(
                                            mainAxisAlignment: MainAxisAlignment.center,
                                            children: [
                                              CircularProgressIndicator(color: AppColors.primaryBlue),
                                              SizedBox(height: 12),
                                              Text('Rendering preview...', style: TextStyle(color: AppColors.secondaryText)),
                                            ],
                                          ),
                                        );
                                      },
                                      errorBuilder: (ctx, err, stack) => Center(
                                        child: Column(
                                          mainAxisAlignment: MainAxisAlignment.center,
                                          children: [
                                            const Icon(Icons.broken_image_outlined, color: AppColors.secondaryText, size: 42),
                                            const SizedBox(height: 10),
                                            const Text('Unable to load preview', style: TextStyle(color: AppColors.primaryNavy)),
                                            const SizedBox(height: 10),
                                            OutlinedButton.icon(
                                              onPressed: () => setState(() {}),
                                              icon: const Icon(Icons.refresh, size: 16),
                                              label: const Text('Retry Preview'),
                                            ),
                                          ],
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            ),
                          if (meta != null) ...[
                            const SizedBox(height: 12),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                              decoration: BoxDecoration(
                                color: AppColors.inputBackground,
                                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                                border: Border.all(color: AppColors.border),
                              ),
                              child: Wrap(
                                spacing: 28,
                                runSpacing: 8,
                                alignment: WrapAlignment.spaceBetween,
                                children: [
                                  StudioMetaChip(label: 'Original Size', value: '${meta.width} × ${meta.height} (${meta.megapixels} MP)'),
                                  StudioMetaChip(label: 'File Size', value: meta.sizeFormatted),
                                  StudioMetaChip(label: 'Format', value: meta.format),
                                  StudioMetaChip(label: 'Estimated Output', value: '$targetW × $targetH (${targetMp.toStringAsFixed(1)} MP)'),
                                  const StudioMetaChip(label: 'Target Profile', value: 'JPEG (sRGB)'),
                                ],
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),

                  // Progress & Log Box
                  if (state.isUpscaling || state.workspaceLogs.isNotEmpty) ...[
                    const SizedBox(height: AppSpacing.lg),
                    StudioPanel(
                      title: state.upscaleStatusText,
                      icon: Icons.analytics_outlined,
                      trailing: Text(
                        '${(state.upscaleProgress * 100).toInt()}%',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: AppColors.primaryBlue),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          ClipRRect(
                            borderRadius: BorderRadius.circular(4),
                            child: LinearProgressIndicator(
                              value: state.upscaleProgress,
                              minHeight: 7,
                              backgroundColor: AppColors.hoverBlue,
                              valueColor: const AlwaysStoppedAnimation<Color>(AppColors.primaryBlue),
                            ),
                          ),
                          if (state.workspaceLogs.isNotEmpty) ...[
                            const SizedBox(height: 10),
                            Container(
                              height: 100,
                              width: double.infinity,
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: AppColors.inputBackground,
                                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                                border: Border.all(color: AppColors.border),
                              ),
                              child: ListView.builder(
                                itemCount: state.workspaceLogs.length,
                                itemBuilder: (ctx, i) => Text(
                                  state.workspaceLogs[i],
                                  style: const TextStyle(
                                    color: AppColors.primaryNavy,
                                    fontFamily: 'Consolas',
                                    fontSize: 11.5,
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),

          // RIGHT INSPECTOR PANEL
          if (_showInspector && !compactMode) ...[
            const SizedBox(width: AppSpacing.xl),
            SizedBox(
              width: AppSpacing.inspectorWidth,
              child: _buildInspectorPanel(state, settings),
            ),
          ],
        ],
      ),
    );
  }

  Widget _zoomBtn(IconData icon, String tip, VoidCallback onTap) {
    return Tooltip(
      message: tip,
      child: InkWell(
        borderRadius: BorderRadius.circular(6),
        onTap: onTap,
        child: Container(
          width: 30,
          height: 30,
          decoration: BoxDecoration(
            color: AppColors.inputBackground,
            borderRadius: BorderRadius.circular(6),
            border: Border.all(color: AppColors.border),
          ),
          child: Icon(icon, size: 16, color: AppColors.primaryNavy),
        ),
      ),
    );
  }

  Widget _buildInspectorPanel(AppState state, settings) {
    return StudioPanel(
      title: 'Upscale Inspector',
      icon: Icons.tune,
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const StudioSectionLabel('AI Enhancement'),
            StudioSegmentedControl<String>(
              value: settings.mode,
              segments: const {'hybrid': 'Vulkan GPU AI', 'cpu_only': 'CPU Lanczos'},
              onChanged: (v) => state.updateSettings(settings.copyWith(mode: v)),
            ),
            const SizedBox(height: 12),

            StudioDropdown<String>(
              label: 'Neural Model',
              value: settings.model,
              items: const [
                DropdownMenuItem(value: 'realesrgan-x4plus', child: Text('RealESRGAN x4plus (Photo)')),
                DropdownMenuItem(value: 'realesrnet-x4plus', child: Text('RealESRNet x4plus (Clean)')),
                DropdownMenuItem(value: 'realesrgan-x4plus-anime', child: Text('RealESRGAN anime (2D Art)')),
              ],
              onChanged: settings.mode == 'hybrid'
                  ? (val) {
                      if (val != null) state.updateSettings(settings.copyWith(model: val));
                    }
                  : null,
            ),
            const SizedBox(height: 12),

            const Text('Upscale Ratio', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
            const SizedBox(height: 5),
            StudioSegmentedControl<int>(
              value: settings.scale,
              segments: const {2: '2× Scale', 4: '4× Scale'},
              onChanged: (v) => state.updateSettings(settings.copyWith(scale: v)),
            ),
            const SizedBox(height: 16),

            const StudioSectionLabel('Hardware & Tiling'),
            StudioDropdown<int>(
              label: 'GPU Tile Size',
              value: settings.tile,
              items: const [
                DropdownMenuItem(value: 0, child: Text('0 (Auto / Hardware Managed)')),
                DropdownMenuItem(value: 64, child: Text('64 (Ultra Safe / 2GB)')),
                DropdownMenuItem(value: 100, child: Text('100 (Safe / 2-3GB)')),
                DropdownMenuItem(value: 128, child: Text('128 (Balanced / 4GB)')),
                DropdownMenuItem(value: 200, child: Text('200 (Optimized / 4-6GB)')),
                DropdownMenuItem(value: 256, child: Text('256 (Performance / 6GB)')),
                DropdownMenuItem(value: 320, child: Text('320 (High-End / 8GB)')),
                DropdownMenuItem(value: 400, child: Text('400 (Maximum / 12GB+)')),
              ],
              onChanged: settings.mode == 'hybrid'
                  ? (val) {
                      if (val != null) state.updateSettings(settings.copyWith(tile: val));
                    }
                  : null,
            ),
            const SizedBox(height: 16),

            const StudioSectionLabel('Export Settings'),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('JPEG Quality', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
                Text('${settings.quality}%', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.primaryBlue)),
              ],
            ),
            Slider(
              value: settings.quality.toDouble(),
              min: 70,
              max: 100,
              divisions: 30,
              onChanged: (val) => state.updateSettings(settings.copyWith(quality: val.round())),
            ),

            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: AppColors.inputBackground,
                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                border: Border.all(color: AppColors.border),
              ),
              child: Row(
                children: [
                  const Icon(Icons.shield_outlined, size: 16, color: AppColors.successGreen),
                  const SizedBox(width: 8),
                  const Expanded(
                    child: Text('Safe Metadata (Strip GPS)', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
                  ),
                  Switch(
                    value: settings.safeMetadata,
                    onChanged: (val) => state.updateSettings(settings.copyWith(safeMetadata: val)),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 18),

            if (state.isUpscaling)
              OutlinedButton.icon(
                icon: const Icon(Icons.stop_circle_outlined, color: AppColors.errorRed, size: 18),
                label: const Text('Cancel Upscaling', style: TextStyle(color: AppColors.errorRed)),
                onPressed: () => state.cancelSingleUpscale(),
                style: OutlinedButton.styleFrom(side: const BorderSide(color: AppColors.errorRed)),
              )
            else
              GradientButton(
                text: 'Start AI Upscale',
                icon: Icons.auto_awesome,
                height: 44,
                onPressed: state.selectedImagePath != null ? () => state.startSingleUpscale() : null,
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyDropZone(AppState state) {
    return StudioPanel(
      padding: EdgeInsets.zero,
      child: InkWell(
        onTap: () => state.pickSingleImage(),
        borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
        child: Container(
          height: 420,
          width: double.infinity,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(AppSpacing.radiusMd),
            color: AppColors.inputBackground,
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 64,
                height: 64,
                decoration: BoxDecoration(
                  color: AppColors.hoverBlue,
                  shape: BoxShape.circle,
                  border: Border.all(color: AppColors.primaryBlue.withOpacity(0.2)),
                ),
                child: const Icon(Icons.add_photo_alternate_outlined, size: 30, color: AppColors.primaryBlue),
              ),
              const SizedBox(height: 14),
              const Text('Select or Drop an Image to Upscale', style: AppTypography.h3),
              const SizedBox(height: 6),
              const Text(
                'Supports JPG, JPEG, PNG (Transparent), WEBP, BMP, TIFF',
                style: AppTypography.bodySecondary,
              ),
              const SizedBox(height: 18),
              GradientButton(
                text: 'Browse Image',
                icon: Icons.folder_open,
                height: 40,
                onPressed: () => state.pickSingleImage(),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
