import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/app_state.dart';
import '../models/app_models.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';
import '../widgets/gradient_button.dart';
import '../widgets/studio_widgets.dart';

class SettingsView extends StatefulWidget {
  const SettingsView({super.key});

  @override
  State<SettingsView> createState() => _SettingsViewState();
}

class _SettingsViewState extends State<SettingsView> {
  late String _inputFolder;
  late String _outputFolder;
  late String _mode;
  late String _model;
  late int _scale;
  late int _tile;
  late int _quality;
  late bool _safeMetadata;
  late int _gpuId;
  late String _resourceProfile;
  late bool _lowResourceMode;
  late String _cpuPreference;
  bool _initialized = false;
  bool _isSaving = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_initialized) {
      final s = context.read<AppState>().settings;
      _inputFolder = s.inputFolder;
      _outputFolder = s.outputFolder;
      _mode = s.mode;
      _model = s.model;
      _scale = s.scale;
      _tile = s.tile;
      _quality = s.quality;
      _safeMetadata = s.safeMetadata;
      _gpuId = s.gpuId;
      _resourceProfile = s.resourceProfile;
      _lowResourceMode = s.lowResourceMode;
      _cpuPreference = s.cpuPreference;
      _initialized = true;
    }
  }

  Future<void> _saveSettings() async {
    setState(() => _isSaving = true);
    final state = context.read<AppState>();
    final newSettings = state.settings.copyWith(
      inputFolder: _inputFolder,
      outputFolder: _outputFolder,
      mode: _mode,
      model: _model,
      scale: _scale,
      tile: _tile,
      quality: _quality,
      safeMetadata: _safeMetadata,
      gpuId: _gpuId,
      resourceProfile: _resourceProfile,
      lowResourceMode: _lowResourceMode,
      cpuPreference: _cpuPreference,
    );
    state.updateSettings(newSettings);
    await state.saveSettingsToBackend();
    await state.refreshStatus();
    if (mounted) {
      StudioToast.show(context, 'Settings saved and resource profile applied.');
    }
    setState(() => _isSaving = false);
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();

    return Container(
      color: AppColors.background,
      padding: const EdgeInsets.all(28.0),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: const [
                    Text('Application Settings', style: AppTypography.h1),
                    SizedBox(height: 4),
                    Text(
                      'Configure persistence, GPU hardware parameters, and Adobe Stock export specifications',
                      style: AppTypography.bodySecondary,
                    ),
                  ],
                ),
                GradientButton(
                  text: _isSaving ? 'Saving...' : 'Save Changes',
                  icon: Icons.check,
                  isLoading: _isSaving,
                  onPressed: _saveSettings,
                ),
              ],
            ),
            const SizedBox(height: 24),
            // Directory Preferences Card
            _buildCard(
              title: 'Default Directory Preferences',
              icon: Icons.folder_special_outlined,
              children: [
                _buildPathRow(
                  label: 'Default Input Folder',
                  path: _inputFolder,
                  onBrowse: () async {
                    final p = await state.api.pickFolder();
                    if (p != null) setState(() => _inputFolder = p);
                  },
                ),
                const SizedBox(height: 16),
                _buildPathRow(
                  label: 'Default Output Folder',
                  path: _outputFolder,
                  onBrowse: () async {
                    final p = await state.api.pickFolder();
                    if (p != null) setState(() => _outputFolder = p);
                  },
                ),
              ],
            ),
            const SizedBox(height: 20),
            // Low-Resource & Hardware Profile Card
            _buildCard(
              title: 'Resource Profile & Low-End Optimization',
              icon: Icons.eco_outlined,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: _buildDropdown<String>(
                        label: 'Processing Resource Profile',
                        value: _resourceProfile,
                        items: const [
                          DropdownMenuItem(value: 'auto', child: Text('Auto (Hardware Detected)')),
                          DropdownMenuItem(value: 'ultra_low', child: Text('Ultra Low Resource (4GB RAM / Integrated)')),
                          DropdownMenuItem(value: 'low', child: Text('Low Resource (8GB RAM / 2GB VRAM)')),
                          DropdownMenuItem(value: 'balanced', child: Text('Balanced')),
                          DropdownMenuItem(value: 'performance', child: Text('Performance (16GB+ RAM / 6GB+ VRAM)')),
                        ],
                        onChanged: (v) { if (v != null) setState(() => _resourceProfile = v); },
                      ),
                    ),
                    const SizedBox(width: 20),
                    Expanded(
                      child: _buildDropdown<String>(
                        label: 'CPU Usage Preference',
                        value: _cpuPreference,
                        items: const [
                          DropdownMenuItem(value: 'low', child: Text('Low (1 Thread, Background Priority)')),
                          DropdownMenuItem(value: 'balanced', child: Text('Balanced (Keep Desktop Responsive)')),
                          DropdownMenuItem(value: 'high', child: Text('High (All Logical Cores)')),
                        ],
                        onChanged: (v) { if (v != null) setState(() => _cpuPreference = v); },
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Low Resource Mode', style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
                  subtitle: const Text(
                    'Reduces tile size, video batch size, and CPU threads, pauses background polling, and preserves output quality.',
                    style: TextStyle(fontSize: 12, color: AppColors.secondaryText),
                  ),
                  value: _lowResourceMode,
                  onChanged: (v) => setState(() => _lowResourceMode = v),
                ),
              ],
            ),
            const SizedBox(height: 20),
            // Collapsible Advanced Hardware & Tile Tuning
            StudioCollapsibleSection(
              title: 'Advanced Hardware & Inference Defaults',
              subtitle: 'Processing mode, neural model, scale factor, and manual GPU tile override',
              icon: Icons.tune,
              initiallyExpanded: false,
              child: Column(
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: _buildDropdown<String>(
                          label: 'Default Processing Mode',
                          value: _mode,
                          items: const [
                            DropdownMenuItem(value: 'hybrid', child: Text('Hybrid GPU AI (Real-ESRGAN)')),
                            DropdownMenuItem(value: 'cpu_only', child: Text('CPU Only (Lanczos Fallback)')),
                          ],
                          onChanged: (v) { if (v != null) setState(() => _mode = v); },
                        ),
                      ),
                      const SizedBox(width: 20),
                      Expanded(
                        child: _buildDropdown<String>(
                          label: 'Default Neural Model',
                          value: _model,
                          items: const [
                            DropdownMenuItem(value: 'realesrgan-x4plus', child: Text('RealESRGAN x4plus (Photos)')),
                            DropdownMenuItem(value: 'realesrnet-x4plus', child: Text('RealESRNet x4plus (Clean) ')),
                            DropdownMenuItem(value: 'realesrgan-x4plus-anime', child: Text('RealESRGAN Anime (Illustrations)')),
                          ],
                          onChanged: (v) { if (v != null) setState(() => _model = v); },
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 20),
                  Row(
                    children: [
                      Expanded(
                        child: _buildDropdown<int>(
                          label: 'Default Scale Factor',
                          value: _scale,
                          items: const [
                            DropdownMenuItem(value: 2, child: Text('2x Magnification')),
                            DropdownMenuItem(value: 4, child: Text('4x Magnification')),
                          ],
                          onChanged: (v) { if (v != null) setState(() => _scale = v); },
                        ),
                      ),
                      const SizedBox(width: 20),
                      Expanded(
                        child: _buildDropdown<int>(
                          label: 'GPU Tile Size (Universal Adaptive Tuning)',
                          value: _tile,
                          items: const [
                            DropdownMenuItem(value: 0, child: Text('0 (Auto / Hardware Managed)')),
                            DropdownMenuItem(value: 64, child: Text('64 (Ultra Safe / Integrated / 2GB)')),
                            DropdownMenuItem(value: 100, child: Text('100 (Safe / 2-3GB VRAM)')),
                            DropdownMenuItem(value: 128, child: Text('128 (Balanced / 4GB VRAM)')),
                            DropdownMenuItem(value: 200, child: Text('200 (Optimized / 4-6GB VRAM)')),
                            DropdownMenuItem(value: 256, child: Text('256 (Performance / 6GB VRAM)')),
                            DropdownMenuItem(value: 320, child: Text('320 (High-End / 8GB VRAM)')),
                            DropdownMenuItem(value: 400, child: Text('400 (Maximum / 12GB+ VRAM)')),
                          ],
                          onChanged: (v) { if (v != null) setState(() => _tile = v); },
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),
            // Adobe Stock Quality & Metadata Compliance Card
            _buildCard(
              title: 'Adobe Stock Compliance & JPEG Quality',
              icon: Icons.verified_user_outlined,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('JPEG Quality: $_quality%', style: AppTypography.h3),
                        const SizedBox(height: 4),
                        const Text(
                          'Adobe Stock recommends 90-100% with sRGB color profile embedded',
                          style: AppTypography.caption,
                        ),
                      ],
                    ),
                    SizedBox(
                      width: 280,
                      child: Slider(
                        value: _quality.toDouble(),
                        min: 70,
                        max: 100,
                        divisions: 30,
                        label: '$_quality%',
                        activeColor: AppColors.primaryBlue,
                        onChanged: (v) => setState(() => _quality = v.round()),
                      ),
                    ),
                  ],
                ),
                const Divider(height: 24, color: AppColors.border),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Adobe Stock Safe Metadata Enforcement', style: AppTypography.h3),
                  subtitle: const Text(
                    'Strip sensitive EXIF tags (GPS, camera serials, personal tags) while preserving title, author, and copyright. '
                    'Normalizes EXIF orientation and embeds a standard sRGB IEC61966-2.1 ICC profile.',
                    style: AppTypography.bodySecondary,
                  ),
                  value: _safeMetadata,
                  activeColor: AppColors.primaryBlue,
                  onChanged: (v) => setState(() => _safeMetadata = v),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildCard({
    required String title,
    required IconData icon,
    required List<Widget> children,
  }) {
    return Container(
      padding: const EdgeInsets.all(22),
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
              Icon(icon, color: AppColors.primaryBlue, size: 20),
              const SizedBox(width: 10),
              Text(title, style: AppTypography.h3),
            ],
          ),
          const SizedBox(height: 14),
          const Divider(height: 1, color: AppColors.border),
          const SizedBox(height: 16),
          ...children,
        ],
      ),
    );
  }

  Widget _buildPathRow({
    required String label,
    required String path,
    required VoidCallback onBrowse,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        Row(
          children: [
            Expanded(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                decoration: BoxDecoration(
                  color: AppColors.background,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: AppColors.border),
                ),
                child: Text(
                  path.isEmpty ? 'Not specified' : path,
                  style: AppTypography.bodySecondary,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ),
            const SizedBox(width: 10),
            OutlinedButton.icon(
              onPressed: onBrowse,
              icon: const Icon(Icons.folder_open, size: 16),
              label: const Text('Browse'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.primaryNavy,
                side: const BorderSide(color: AppColors.border),
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildDropdown<T>({
    required String label,
    required T value,
    required List<DropdownMenuItem<T>> items,
    required ValueChanged<T?> onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            color: AppColors.white,
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: AppColors.border),
          ),
          child: DropdownButtonHideUnderline(
            child: DropdownButton<T>(
              value: value,
              isExpanded: true,
              items: items,
              onChanged: onChanged,
            ),
          ),
        ),
      ],
    );
  }
}
