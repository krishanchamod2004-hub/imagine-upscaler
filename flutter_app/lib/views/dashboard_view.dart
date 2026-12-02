import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';
import '../providers/app_state.dart';
import '../widgets/gradient_button.dart';
import '../widgets/status_badge.dart';

class DashboardView extends StatelessWidget {
  const DashboardView({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final stats = state.statistics;
    final engine = state.engineStatus;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(28),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Quick Start Banner
          Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              gradient: AppColors.heroGradient,
              borderRadius: BorderRadius.circular(16),
              boxShadow: [
                BoxShadow(
                  color: AppColors.primaryNavy.withOpacity(0.15),
                  blurRadius: 20,
                  offset: const Offset(0, 8),
                )
              ],
            ),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.15),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: const Text(
                          'Adobe Stock Production Ready',
                          style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600),
                        ),
                      ),
                      const SizedBox(height: 12),
                      const Text(
                        'AI Upscaler Pro Engine',
                        style: TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Real-ESRGAN Vulkan GPU inference with sRGB export, orientation correction, and Adobe Stock Safe Metadata.',
                        style: TextStyle(color: Colors.white.withOpacity(0.85), fontSize: 13),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 24),
                GradientButton(
                  text: 'Start Upscaling',
                  icon: Icons.add_photo_alternate,
                  gradient: const LinearGradient(colors: [AppColors.primaryBlue, AppColors.purpleAccent]),
                  onPressed: () => state.setPage(1),
                ),
              ],
            ),
          ),

          const SizedBox(height: 24),

          // 4 Statistics Cards
          Row(
            children: [
              Expanded(
                child: _buildStatCard(
                  title: 'Total Processed',
                  value: stats.totalProcessed.toString(),
                  icon: Icons.photo_library_outlined,
                  color: AppColors.primaryBlue,
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: _buildStatCard(
                  title: 'Successful Images',
                  value: stats.successful.toString(),
                  icon: Icons.check_circle_outline,
                  color: AppColors.successGreen,
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: _buildStatCard(
                  title: 'Failed Images',
                  value: stats.failed.toString(),
                  icon: Icons.error_outline,
                  color: AppColors.errorRed,
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: _buildStatCard(
                  title: 'Total Output Size',
                  value: stats.formattedTotalSize,
                  icon: Icons.data_usage_outlined,
                  color: AppColors.purpleAccent,
                ),
              ),
            ],
          ),

          const SizedBox(height: 24),

          // Hardware & Engine Status Cards
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // GPU Card
              Expanded(
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Row(
                              children: const [
                                Icon(Icons.memory, color: AppColors.primaryBlue, size: 20),
                                SizedBox(width: 10),
                                Text('GPU & Vulkan Acceleration', style: AppTypography.h3),
                              ],
                            ),
                            StatusBadge(
                              label: engine.vulkanReady ? 'Vulkan Active' : 'Offline',
                              isSuccess: engine.vulkanReady,
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        _buildInfoRow('Device Name', engine.primaryGpu),
                        _buildInfoRow('Target Hardware', 'NVIDIA GeForce GTX 970 (4GB VRAM)'),
                        _buildInfoRow('Recommended Tile', '128 (Safe memory budget)'),
                        _buildInfoRow('Compute API', 'Vulkan NCNN'),
                      ],
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 16),

              // Engine Card
              Expanded(
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Row(
                              children: const [
                                Icon(Icons.bolt, color: AppColors.purpleAccent, size: 20),
                                SizedBox(width: 10),
                                Text('Real-ESRGAN Core', style: AppTypography.h3),
                              ],
                            ),
                            StatusBadge(
                              label: engine.engineInstalled ? 'Engine Ready' : 'Executable Missing',
                              isSuccess: engine.engineInstalled,
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        _buildInfoRow('Installed Models', '${engine.availableModels.length} models detected'),
                        _buildInfoRow('Default Model', state.settings.model),
                        _buildInfoRow('Output Policy', '4MP Min / 100MP Max / 45MB Limit'),
                        _buildInfoRow('Adobe Stock Safe EXIF', state.settings.safeMetadata ? 'Active (GPS Removed)' : 'Preserve Full'),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),

          const SizedBox(height: 24),

          // Recent Activity Section
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('Recent Processing Activity', style: AppTypography.h3),
                      if (stats.recentActivity.isNotEmpty)
                        TextButton.icon(
                          icon: const Icon(Icons.history, size: 16),
                          label: const Text('View All History'),
                          onPressed: () => state.setPage(3),
                        ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  if (stats.recentActivity.isEmpty)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 40),
                      alignment: Alignment.center,
                      child: Column(
                        children: [
                          Icon(Icons.image_search_outlined, size: 48, color: AppColors.secondaryText.withOpacity(0.5)),
                          const SizedBox(height: 12),
                          const Text('No processing activity yet', style: AppTypography.bodySecondary),
                          const SizedBox(height: 16),
                          GradientButton(
                            text: 'Upscale an Image',
                            icon: Icons.add,
                            onPressed: () => state.setPage(1),
                          ),
                        ],
                      ),
                    )
                  else
                    ListView.separated(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      itemCount: stats.recentActivity.length.clamp(0, 5),
                      separatorBuilder: (ctx, i) => const Divider(),
                      itemBuilder: (ctx, i) {
                        final record = stats.recentActivity[i];
                        final isSuccess = record.status == 'success';

                        return ListTile(
                          contentPadding: EdgeInsets.zero,
                          leading: Container(
                            width: 44,
                            height: 44,
                            decoration: BoxDecoration(
                              color: isSuccess ? AppColors.hoverBlue : const Color(0xFFFEF2F2),
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Icon(
                              isSuccess ? Icons.image : Icons.broken_image,
                              color: isSuccess ? AppColors.primaryBlue : AppColors.errorRed,
                              size: 22,
                            ),
                          ),
                          title: Text(
                            record.originalName,
                            style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                          ),
                          subtitle: Text(
                            '${record.model} • ${record.scale} • ${record.outputDims} • ${record.outputSizeFormatted}',
                            style: AppTypography.bodySecondary,
                          ),
                          trailing: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              StatusBadge(
                                label: isSuccess ? '${record.durationSeconds}s' : 'Failed',
                                isSuccess: isSuccess,
                              ),
                              if (isSuccess && record.outputPath.isNotEmpty) ...[
                                const SizedBox(width: 8),
                                IconButton(
                                  icon: const Icon(Icons.folder_open, size: 18),
                                  tooltip: 'Open in Explorer',
                                  onPressed: () => state.openFile(record.outputPath),
                                ),
                              ],
                            ],
                          ),
                        );
                      },
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStatCard({
    required String title,
    required String value,
    required IconData icon,
    required Color color,
  }) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(title, style: AppTypography.caption),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: color.withOpacity(0.1),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Icon(icon, color: color, size: 18),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(value, style: AppTypography.statNumber),
          ],
        ),
      ),
    );
  }

  Widget _buildInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: AppTypography.bodySecondary),
          Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.primaryNavy)),
        ],
      ),
    );
  }
}
