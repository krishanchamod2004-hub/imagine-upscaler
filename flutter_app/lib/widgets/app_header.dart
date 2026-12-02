import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../theme/colors.dart';
import '../theme/spacing.dart';
import '../providers/app_state.dart';
import 'status_badge.dart';

class AppHeader extends StatelessWidget {
  final String title;
  final String? subtitle;

  const AppHeader({
    super.key,
    required this.title,
    this.subtitle,
  });

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final res = state.engineStatus.resources;
    final ramMb = res['app_ram_mb'] ?? '--';
    final cpuPct = res['cpu_percent'] ?? '--';
    final profLabel = res['active_profile_label'] ?? 'Auto';
    final tile = res['effective_tile'] ?? state.engineStatus.recommendedTile;
    final bool busy = state.isUpscaling || state.isBatchProcessing || state.isVideoUpscaling || state.isBatchVideoProcessing;

    return Container(
      height: AppSpacing.headerHeight,
      padding: const EdgeInsets.symmetric(horizontal: 24),
      decoration: const BoxDecoration(
        color: AppColors.white,
        border: Border(
          bottom: BorderSide(color: AppColors.border, width: 1),
        ),
      ),
      child: Row(
        children: [
          // Page Title & Subtitle
          Expanded(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 17.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.primaryNavy,
                    letterSpacing: -0.2,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
                if (subtitle != null && subtitle!.isNotEmpty)
                  Text(
                    subtitle!,
                    style: const TextStyle(fontSize: 12, color: AppColors.secondaryText),
                    overflow: TextOverflow.ellipsis,
                  ),
              ],
            ),
          ),

          // Live Resource Monitor Pill
          Flexible(
            flex: 0,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: AppColors.inputBackground,
                borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                border: Border.all(color: AppColors.border),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.speed, size: 14, color: AppColors.primaryBlue),
                  const SizedBox(width: 6),
                  Text(
                    '$profLabel • ${ramMb}MB • CPU $cpuPct% • Tile $tile',
                    style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),

          // Engine Status Chip
          StatusBadge(
            label: busy ? 'Processing' : 'Ready',
            isSuccess: state.engineStatus.engineInstalled,
            isWarning: busy,
            icon: Icons.bolt,
          ),
          const SizedBox(width: 8),

          // Settings shortcut button
          Tooltip(
            message: 'Application Settings',
            child: InkWell(
              borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
              onTap: () => state.setPage(5),
              child: Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: AppColors.inputBackground,
                  borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
                  border: Border.all(color: AppColors.border),
                ),
                child: const Icon(Icons.settings_outlined, color: AppColors.primaryNavy, size: 18),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
