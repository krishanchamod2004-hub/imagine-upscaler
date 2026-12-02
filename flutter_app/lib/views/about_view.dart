import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/app_state.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';

class AboutView extends StatelessWidget {
  const AboutView({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final engine = state.engineStatus;

    return Container(
      color: AppColors.background,
      padding: const EdgeInsets.all(28.0),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // App Banner
            Container(
              padding: const EdgeInsets.all(28),
              decoration: BoxDecoration(
                gradient: AppColors.primaryGradient,
                borderRadius: BorderRadius.circular(16),
                boxShadow: [
                  BoxShadow(
                    color: AppColors.primaryBlue.withOpacity(0.25),
                    blurRadius: 18,
                    offset: const Offset(0, 6),
                  ),
                ],
              ),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: AppColors.white,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Image.asset('assets/logo.png', width: 44, height: 44, fit: BoxFit.contain),
                  ),
                  const SizedBox(width: 24),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'IMAGINE — AI Image & Video Upscaler',
                          style: AppTypography.h1.copyWith(color: Colors.white),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          'Version 2.0.0 Production Release • Windows 64-bit Studio',
                          style: AppTypography.bodySecondary.copyWith(color: Colors.white.withOpacity(0.88)),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),
            // Adobe Stock Submission Guidelines Card
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: AppColors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: const [
                      Icon(Icons.checklist_rtl_rounded, color: AppColors.primaryBlue, size: 22),
                      SizedBox(width: 10),
                      Text('Adobe Stock Contributor Quality Standards', style: AppTypography.h2),
                    ],
                  ),
                  const SizedBox(height: 14),
                  const Divider(height: 1, color: AppColors.border),
                  const SizedBox(height: 16),
                  _buildGuideline(
                    icon: Icons.aspect_ratio,
                    title: 'Resolution: 4 Megapixels to 100 Megapixels',
                    description: 'Adobe Stock requires images to be at least 4 MP (e.g. 2400x1600 or equivalent) and not exceed 100 MP. Images failing this range are rejected by automated ingestion.',
                  ),
                  _buildGuideline(
                    icon: Icons.data_usage,
                    title: 'Maximum File Size: 45 Megabytes',
                    description: 'Generated JPEG output must not exceed 45 MB. The engine monitors and validates output size strictly.',
                  ),
                  _buildGuideline(
                    icon: Icons.color_lens_outlined,
                    title: 'sRGB IEC61966-2.1 Color Profile',
                    description: 'All assets are converted and verified to standard sRGB space to ensure exact color fidelity across Adobe Stock reviewers and buyers.',
                  ),
                  _buildGuideline(
                    icon: Icons.security,
                    title: 'Safe EXIF & Privacy Protection',
                    description: 'Sensitive GPS location data and device identifying tags are stripped while retaining professional title, copyright, and creator attribution tags.',
                  ),
                  _buildGuideline(
                    icon: Icons.high_quality,
                    title: 'Artifact-Free Real-ESRGAN Reconstruction',
                    description: 'High-order super-resolution removes compression macroblocking without introducing cartoonish smoothing, preserving micro-textures required for commercial stock acceptance.',
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),
            // System Environment Summary Card
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: AppColors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Environment Runtime Information', style: AppTypography.h3),
                  const SizedBox(height: 12),
                  _buildEnvRow('Engine Binary', engine.enginePath),
                  _buildEnvRow('Models Directory', engine.modelsDir),
                  _buildEnvRow('Active GPU Device', engine.primaryGpu),
                  _buildEnvRow('Vulkan Hardware Acceleration', engine.vulkanReady ? 'Supported & Enabled' : 'Disabled (CPU Fallback)'),
                  _buildEnvRow('Image Processing Library', 'Pillow 10.x with ImageCms & ICC support'),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGuideline({
    required IconData icon,
    required String title,
    required String description,
  }) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: AppColors.primaryBlue.withOpacity(0.08),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Icon(icon, color: AppColors.primaryBlue, size: 20),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: AppTypography.h3),
                const SizedBox(height: 4),
                Text(description, style: AppTypography.bodySecondary),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEnvRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 200,
            child: Text(label, style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600)),
          ),
          Expanded(
            child: Text(
              value,
              style: AppTypography.caption.copyWith(color: AppColors.primaryNavy),
            ),
          ),
        ],
      ),
    );
  }
}
