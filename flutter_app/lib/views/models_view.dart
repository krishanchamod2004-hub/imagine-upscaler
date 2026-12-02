import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/app_state.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';
import '../widgets/status_badge.dart';

class ModelsView extends StatelessWidget {
  const ModelsView({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final models = state.models;
    final engineStatus = state.engineStatus;
    final gpuDetected = engineStatus.vulkanReady;
    final gpuDevice = engineStatus.primaryGpu;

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
                    Text('AI Models & Acceleration Engine', style: AppTypography.h1),
                    SizedBox(height: 4),
                    Text(
                      'Manage Real-ESRGAN NCNN Vulkan weights, Vulkan device runtime, and fallback engines',
                      style: AppTypography.bodySecondary,
                    ),
                  ],
                ),
                OutlinedButton.icon(
                  onPressed: () => state.refreshAll(),
                  icon: const Icon(Icons.refresh, size: 16),
                  label: const Text('Check Runtime'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppColors.primaryNavy,
                    side: const BorderSide(color: AppColors.border),
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            // Hardware & Engine Summary Cards
            Row(
              children: [
                Expanded(
                  child: _buildInfoCard(
                    title: 'Inference Engine',
                    badge: StatusBadge(
                      isSuccess: engineStatus.engineInstalled,
                      label: engineStatus.engineInstalled ? 'REAL-ESRGAN READY' : 'ENGINE MISSING',
                    ),
                    icon: Icons.memory,
                    details: [
                      _buildRow('Binary Name', 'realesrgan-ncnn-vulkan.exe'),
                      _buildRow('Inference Backend', 'Vulkan NCNN C++'),
                      _buildRow('Status', engineStatus.engineInstalled ? 'Operational' : 'Executable not found in models/'),
                    ],
                  ),
                ),
                const SizedBox(width: 20),
                Expanded(
                  child: _buildInfoCard(
                    title: 'Hardware Acceleration',
                    badge: StatusBadge(
                      isSuccess: gpuDetected,
                      label: gpuDetected ? 'VULKAN GPU ACTIVE' : 'CPU ONLY FALLBACK',
                    ),
                    icon: Icons.speed,
                    details: [
                      _buildRow('Device Name', gpuDevice),
                      _buildRow('Hardware Architecture', gpuDetected ? 'Universal Vulkan GPU Acceleration' : 'Universal Multi-Core CPU'),
                      _buildRow('Adaptive Tile Budget', gpuDetected ? 'Dynamic VRAM Adaptive Tile' : 'CPU Lanczos (Full Frame)'),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 28),
            const Text('Installed Neural Network Weights', style: AppTypography.h2),
            const SizedBox(height: 12),
            // Models List
            Container(
              decoration: BoxDecoration(
                color: AppColors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.border),
              ),
              child: ListView.separated(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                itemCount: models.length,
                separatorBuilder: (c, i) => const Divider(height: 1, color: AppColors.border),
                itemBuilder: (context, index) {
                  final m = models[index];
                  return Padding(
                    padding: const EdgeInsets.all(20.0),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: m.installed ? AppColors.primaryBlue.withOpacity(0.08) : Colors.grey.withOpacity(0.1),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Icon(
                            Icons.auto_awesome,
                            color: m.installed ? AppColors.primaryBlue : AppColors.secondaryText,
                            size: 24,
                          ),
                        ),
                        const SizedBox(width: 18),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Text(m.name, style: AppTypography.h3),
                                  const SizedBox(width: 12),
                                  StatusBadge(
                                    isSuccess: m.installed,
                                    label: m.installed ? 'INSTALLED & VERIFIED' : 'FILES MISSING',
                                  ),
                                ],
                              ),
                              const SizedBox(height: 6),
                              Text(m.description, style: AppTypography.bodySecondary),
                              const SizedBox(height: 10),
                              Row(
                                children: [
                                  _buildTag('Param File: ${m.id}.param', m.installed),
                                  const SizedBox(width: 8),
                                  _buildTag('Bin File: ${m.id}.bin', m.installed),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
            const SizedBox(height: 28),
            // Diagnostics & Instructions
            Container(
              padding: const EdgeInsets.all(22),
              decoration: BoxDecoration(
                color: AppColors.primaryNavy.withOpacity(0.03),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Row(
                    children: [
                      Icon(Icons.info_outline, color: AppColors.primaryBlue, size: 20),
                      const SizedBox(width: 8),
                      Text('AI Model Installation & Directory Standards', style: AppTypography.h3),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    'All model architecture weights must reside in the models/ folder alongside realesrgan-ncnn-vulkan.exe. '
                    'Each model requires both its .param structure file and .bin weight matrix. '
                    'In the event of an out-of-memory (OOM) or missing driver condition, the engine will automatically gracefully fall back to CPU Lanczos high-order reconstruction.',
                    style: AppTypography.bodySecondary.copyWith(height: 1.5),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInfoCard({
    required String title,
    required Widget badge,
    required IconData icon,
    required List<Widget> details,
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
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Icon(icon, color: AppColors.primaryBlue, size: 22),
                  const SizedBox(width: 10),
                  Text(title, style: AppTypography.h3),
                ],
              ),
              badge,
            ],
          ),
          const SizedBox(height: 16),
          const Divider(height: 1, color: AppColors.border),
          const SizedBox(height: 14),
          ...details,
        ],
      ),
    );
  }

  Widget _buildRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: AppTypography.caption),
          Text(value, style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
        ],
      ),
    );
  }

  Widget _buildTag(String text, bool ok) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: ok ? AppColors.successGreen.withOpacity(0.08) : Colors.red.withOpacity(0.08),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w500,
          color: ok ? AppColors.successGreen : AppColors.errorRed,
        ),
      ),
    );
  }
}
