import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';
import '../providers/app_state.dart';
import '../widgets/gradient_button.dart';
import '../widgets/status_badge.dart';

class BatchProcessingView extends StatefulWidget {
  const BatchProcessingView({super.key});

  @override
  State<BatchProcessingView> createState() => _BatchProcessingViewState();
}

class _BatchProcessingViewState extends State<BatchProcessingView> {
  int _tabIndex = 0; // 0 = Images, 1 = Videos

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();

    return SingleChildScrollView(
      padding: const EdgeInsets.all(28),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              ChoiceChip(
                label: const Text('Image Batch Queue'),
                selected: _tabIndex == 0,
                onSelected: (_) => setState(() => _tabIndex = 0),
              ),
              const SizedBox(width: 10),
              ChoiceChip(
                label: const Text('Video Batch Queue'),
                selected: _tabIndex == 1,
                onSelected: (_) => setState(() => _tabIndex = 1),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (_tabIndex == 1) ...[
            _buildVideoBatch(state),
          ] else ...[
          // Top Controls Header
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Row(
                children: [
                  GradientButton(
                    text: 'Select Images',
                    icon: Icons.photo_library_outlined,
                    onPressed: state.isBatchProcessing ? null : () => state.pickBatchFiles(),
                  ),
                  const SizedBox(width: 12),
                  OutlinedButton.icon(
                    icon: const Icon(Icons.folder_open, size: 18),
                    label: const Text('Select Folder'),
                    onPressed: state.isBatchProcessing ? null : () => state.pickBatchFolder(),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.primaryNavy,
                      side: const BorderSide(color: AppColors.border),
                      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                  ),
                  const Spacer(),
                  if (state.isBatchProcessing)
                    OutlinedButton.icon(
                      icon: const Icon(Icons.cancel, color: AppColors.errorRed, size: 18),
                      label: const Text('Cancel Batch', style: TextStyle(color: AppColors.errorRed, fontWeight: FontWeight.w600)),
                      onPressed: () => state.cancelBatchProcessing(),
                      style: OutlinedButton.styleFrom(
                        side: const BorderSide(color: AppColors.errorRed),
                        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                      ),
                    )
                  else
                    GradientButton(
                      text: 'Start Batch Processing',
                      icon: Icons.play_arrow,
                      onPressed: (state.batchFiles.isNotEmpty || state.batchFolder != null)
                          ? () => state.startBatchProcessing()
                          : null,
                    ),
                  const SizedBox(width: 12),
                  IconButton(
                    icon: const Icon(Icons.folder_shared_outlined, color: AppColors.primaryBlue),
                    tooltip: 'Open Output Folder',
                    onPressed: () => state.openOutputFolder(),
                  ),
                ],
              ),
            ),
          ),

          const SizedBox(height: 20),

          // Overall Progress & Counters Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(22),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Batch Progress Status', style: AppTypography.h3),
                          const SizedBox(height: 4),
                          Text(
                            state.batchFolder != null
                                ? 'Folder mode: ${state.batchFolder}'
                                : '${state.batchFiles.length} files selected in queue',
                            style: AppTypography.bodySecondary,
                          ),
                        ],
                      ),
                      Row(
                        children: [
                          StatusBadge(
                            label: '${state.batchSuccessCount} Succeeded',
                            isSuccess: true,
                          ),
                          const SizedBox(width: 8),
                          StatusBadge(
                            label: '${state.batchFailedCount} Failed',
                            isSuccess: false,
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 20),

                  // Overall Progress Bar
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        state.isBatchProcessing
                            ? 'Processing file ${state.batchCurrentIndex} of ${state.batchTotalFiles}: ${state.batchCurrentFilename}'
                            : (state.batchOverallProgress >= 1.0 ? 'Batch Complete' : 'Ready'),
                        style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13, color: AppColors.primaryNavy),
                      ),
                      Text(
                        '${(state.batchOverallProgress * 100).toInt()}%',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: AppColors.primaryBlue),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(6),
                    child: LinearProgressIndicator(
                      value: state.batchOverallProgress,
                      minHeight: 10,
                      backgroundColor: AppColors.border,
                      valueColor: const AlwaysStoppedAnimation<Color>(AppColors.primaryBlue),
                    ),
                  ),

                  // Current Item Progress Bar
                  if (state.isBatchProcessing) ...[
                    const SizedBox(height: 14),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Current item: ${state.batchCurrentItemStatus}',
                          style: AppTypography.caption,
                        ),
                        Text(
                          '${(state.batchCurrentItemProgress * 100).toInt()}%',
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.secondaryText),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(4),
                      child: LinearProgressIndicator(
                        value: state.batchCurrentItemProgress,
                        minHeight: 5,
                        backgroundColor: AppColors.border,
                        valueColor: const AlwaysStoppedAnimation<Color>(AppColors.purpleAccent),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),

          const SizedBox(height: 20),

          // Batch Queue & Live Log Split
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Queue List
              Expanded(
                flex: 55,
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Processing Queue', style: AppTypography.h3),
                        const SizedBox(height: 12),
                        if (state.batchFiles.isEmpty && state.batchFolder == null)
                          Container(
                            padding: const EdgeInsets.all(40),
                            alignment: Alignment.center,
                            child: const Text('No images loaded in batch queue.', style: AppTypography.bodySecondary),
                          )
                        else
                          SizedBox(
                            height: 320,
                            child: ListView.separated(
                              itemCount: state.batchFiles.length,
                              separatorBuilder: (ctx, i) => const Divider(),
                              itemBuilder: (ctx, i) {
                                final filePath = state.batchFiles[i];
                                final name = filePath.split(RegExp(r'[\\/]')).last;
                                final bool isCurrent = state.isBatchProcessing && state.batchCurrentFilename == name;

                                return ListTile(
                                  dense: true,
                                  contentPadding: EdgeInsets.zero,
                                  leading: Icon(
                                    isCurrent ? Icons.sync : Icons.image,
                                    color: isCurrent ? AppColors.primaryBlue : AppColors.secondaryText,
                                    size: 18,
                                  ),
                                  title: Text(
                                    name,
                                    style: TextStyle(
                                      fontWeight: isCurrent ? FontWeight.w700 : FontWeight.w500,
                                      color: isCurrent ? AppColors.primaryBlue : AppColors.primaryNavy,
                                      fontSize: 13,
                                    ),
                                  ),
                                  trailing: isCurrent
                                      ? const SizedBox(
                                          width: 14,
                                          height: 14,
                                          child: CircularProgressIndicator(strokeWidth: 2),
                                        )
                                      : null,
                                );
                              },
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ),

              const SizedBox(width: 20),

              // Live Logs Console
              Expanded(
                flex: 45,
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: const [
                            Text('Batch Execution Log', style: AppTypography.h3),
                            Text('Real-time', style: TextStyle(fontSize: 11, color: AppColors.secondaryText)),
                          ],
                        ),
                        const SizedBox(height: 12),
                        Container(
                          height: 320,
                          width: double.infinity,
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: const Color(0xFF0F172A),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: state.batchLogs.isEmpty
                              ? const Center(
                                  child: Text('Logs will appear here once processing starts.', style: TextStyle(color: Colors.white38, fontSize: 12)),
                                )
                              : ListView.builder(
                                  itemCount: state.batchLogs.length,
                                  itemBuilder: (ctx, i) {
                                    final log = state.batchLogs[i];
                                    final isErr = log.contains('ERROR') || log.contains('FAILED');
                                    final isSuccess = log.contains('SUCCESS');

                                    return Padding(
                                      padding: const EdgeInsets.only(bottom: 3),
                                      child: Text(
                                        log,
                                        style: TextStyle(
                                          fontFamily: 'Consolas',
                                          fontSize: 11.5,
                                          color: isErr
                                              ? AppColors.errorRed
                                              : (isSuccess ? AppColors.successGreen : const Color(0xFF94A3B8)),
                                        ),
                                      ),
                                    );
                                  },
                                ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
          ],
        ],
      ),
    );
  }

  Widget _buildVideoBatch(AppState state) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              children: [
                GradientButton(
                  text: 'Select Videos',
                  icon: Icons.video_library_outlined,
                  onPressed: state.isBatchVideoProcessing ? null : () => state.selectBatchVideoFiles(),
                ),
                const SizedBox(width: 12),
                OutlinedButton.icon(
                  icon: const Icon(Icons.folder_open, size: 18),
                  label: const Text('Select Video Folder'),
                  onPressed: state.isBatchVideoProcessing ? null : () => state.selectBatchVideoFolder(),
                ),
                const SizedBox(width: 12),
                if (!state.isBatchVideoProcessing && (state.batchVideoFiles.isNotEmpty || state.batchVideoFolder != null))
                  TextButton.icon(
                    onPressed: () => state.clearBatchVideos(),
                    icon: const Icon(Icons.clear_all, size: 18),
                    label: const Text('Clear Queue'),
                  ),
                const Spacer(),
                if (state.isBatchVideoProcessing)
                  OutlinedButton.icon(
                    icon: const Icon(Icons.cancel, color: AppColors.errorRed, size: 18),
                    label: const Text('Cancel Batch', style: TextStyle(color: AppColors.errorRed)),
                    onPressed: () => state.cancelBatchVideoProcessing(),
                  )
                else
                  GradientButton(
                    text: 'Start Video Batch',
                    icon: Icons.play_arrow,
                    onPressed: (state.batchVideoFiles.isNotEmpty || state.batchVideoFolder != null)
                        ? () => state.startBatchVideoProcessing()
                        : null,
                  ),
                const SizedBox(width: 12),
                IconButton(
                  icon: const Icon(Icons.folder_shared_outlined, color: AppColors.primaryBlue),
                  tooltip: 'Open Output Folder',
                  onPressed: () => state.openOutputFolder(),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      state.batchVideoCurrentFilename.isNotEmpty
                          ? 'Processing: ${state.batchVideoCurrentFilename} (${state.batchVideoCurrentStage})'
                          : 'Sequential GPU-Safe Video Queue',
                      style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
                    ),
                    const Spacer(),
                    Text(
                      '${state.batchVideoSuccessCount} Done | ${state.batchVideoFailedCount} Failed | ${state.batchVideoTotalFiles} Total',
                      style: const TextStyle(fontSize: 12, color: AppColors.secondaryText),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                LinearProgressIndicator(
                  value: state.batchVideoOverallProgress,
                  minHeight: 8,
                  backgroundColor: AppColors.hoverBlue,
                  valueColor: const AlwaysStoppedAnimation<Color>(AppColors.primaryBlue),
                ),
                const SizedBox(height: 8),
                LinearProgressIndicator(
                  value: state.batchVideoCurrentItemProgress,
                  minHeight: 5,
                  backgroundColor: AppColors.hoverBlue,
                  valueColor: const AlwaysStoppedAnimation<Color>(AppColors.purpleAccent),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  state.batchVideoFolder != null
                      ? 'Folder: ${state.batchVideoFolder}'
                      : 'Queued Videos (${state.batchVideoFiles.length})',
                  style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.primaryNavy),
                ),
                const SizedBox(height: 10),
                if (state.batchVideoFiles.isEmpty && state.batchVideoFolder == null)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 24),
                    child: Center(
                      child: Text('No videos queued. Select multiple videos or a folder.',
                          style: TextStyle(color: AppColors.secondaryText)),
                    ),
                  )
                else
                  ...state.batchVideoFiles.map((f) {
                    final fname = f.split(RegExp(r'[\\/]')).last;
                    final st = state.batchVideoStatuses[fname] ?? state.batchVideoStatuses[f] ?? 'Queued';
                    return ListTile(
                      dense: true,
                      leading: const Icon(Icons.movie_outlined, color: AppColors.primaryBlue),
                      title: Text(fname, style: const TextStyle(fontWeight: FontWeight.w600)),
                      subtitle: Text(f, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11)),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          StatusBadge(label: st, isSuccess: st == 'Complete' || st == 'Queued', isWarning: st != 'Complete' && st != 'Queued'),
                          if (!state.isBatchVideoProcessing)
                            IconButton(
                              icon: const Icon(Icons.close, size: 16),
                              onPressed: () => state.removeBatchVideoFile(f),
                            ),
                        ],
                      ),
                    );
                  }),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
