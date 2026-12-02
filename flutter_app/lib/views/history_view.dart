import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/app_state.dart';
import '../theme/colors.dart';
import '../theme/typography.dart';
import '../widgets/status_badge.dart';

class HistoryView extends StatefulWidget {
  const HistoryView({super.key});

  @override
  State<HistoryView> createState() => _HistoryViewState();
}

class _HistoryViewState extends State<HistoryView> {
  String _searchQuery = '';
  String _statusFilter = 'all';
  int _tabIndex = 0; // 0 = Images, 1 = Videos

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    var items = state.history;

    if (_searchQuery.isNotEmpty) {
      final q = _searchQuery.toLowerCase();
      items = items.where((h) =>
        h.originalName.toLowerCase().contains(q) ||
        h.outputName.toLowerCase().contains(q) ||
        h.model.toLowerCase().contains(q)
      ).toList();
    }

    if (_statusFilter != 'all') {
      items = items.where((h) => h.status.toLowerCase() == _statusFilter).toList();
    }

    return Container(
      color: AppColors.background,
      padding: const EdgeInsets.all(28.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Text('Processing History', style: AppTypography.h1),
                  SizedBox(height: 4),
                  Text(
                    'Audit log and records of all upscaled assets with Adobe Stock specs',
                    style: AppTypography.bodySecondary,
                  ),
                ],
              ),
              Row(
                children: [
                  OutlinedButton.icon(
                    onPressed: () => state.refreshAll(),
                    icon: const Icon(Icons.refresh, size: 16),
                    label: const Text('Refresh'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.primaryNavy,
                      side: const BorderSide(color: AppColors.border),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    ),
                  ),
                  const SizedBox(width: 12),
                  OutlinedButton.icon(
                    onPressed: (_tabIndex == 0 ? items.isEmpty : state.videoHistory.isEmpty)
                        ? null
                        : () => _confirmClearHistory(context, state),
                    icon: const Icon(Icons.delete_sweep, size: 16, color: AppColors.errorRed),
                    label: const Text('Clear History', style: TextStyle(color: AppColors.errorRed)),
                    style: OutlinedButton.styleFrom(
                      side: const BorderSide(color: AppColors.border),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              ChoiceChip(
                label: Text('Image History (${state.history.length})'),
                selected: _tabIndex == 0,
                onSelected: (_) => setState(() => _tabIndex = 0),
              ),
              const SizedBox(width: 10),
              ChoiceChip(
                label: Text('Video History (${state.videoHistory.length})'),
                selected: _tabIndex == 1,
                onSelected: (_) => setState(() => _tabIndex = 1),
              ),
            ],
          ),
          if (_tabIndex == 1) ...[
            const SizedBox(height: 16),
            Expanded(child: _buildVideoHistoryList(state)),
          ] else ...[
          const SizedBox(height: 20),
          // Filter Bar
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: AppColors.white,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: AppColors.border),
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    onChanged: (v) => setState(() => _searchQuery = v),
                    decoration: InputDecoration(
                      hintText: 'Search by file name or model...',
                      prefixIcon: const Icon(Icons.search, color: AppColors.secondaryText, size: 20),
                      isDense: true,
                      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(8),
                        borderSide: const BorderSide(color: AppColors.border),
                      ),
                      enabledBorder: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(8),
                        borderSide: const BorderSide(color: AppColors.border),
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 16),
                DropdownButton<String>(
                  value: _statusFilter,
                  underline: const SizedBox(),
                  borderRadius: BorderRadius.circular(8),
                  items: const [
                    DropdownMenuItem(value: 'all', child: Text('All Statuses')),
                    DropdownMenuItem(value: 'success', child: Text('Success Only')),
                    DropdownMenuItem(value: 'failed', child: Text('Failed Only')),
                  ],
                  onChanged: (val) {
                    if (val != null) setState(() => _statusFilter = val);
                  },
                ),
              ],
            ),
          ),
          const SizedBox(height: 20),
          // Table or Empty State
          Expanded(
            child: Container(
              decoration: BoxDecoration(
                color: AppColors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppColors.border),
              ),
              child: items.isEmpty
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.history_toggle_off, size: 56, color: AppColors.secondaryText.withOpacity(0.4)),
                          const SizedBox(height: 12),
                          const Text('No processing records found', style: AppTypography.h3),
                          const SizedBox(height: 6),
                          Text(
                            _searchQuery.isNotEmpty
                                ? 'No results matched "$_searchQuery"'
                                : 'Upscaled images will be recorded here with metadata & execution metrics.',
                            style: AppTypography.bodySecondary,
                          ),
                        ],
                      ),
                    )
                  : ListView.separated(
                      itemCount: items.length,
                      separatorBuilder: (c, i) => const Divider(height: 1, color: AppColors.border),
                      itemBuilder: (context, index) {
                        final item = items[index];
                        final isSuccess = item.status == 'success';
                        return Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
                          child: Row(
                            children: [
                              StatusBadge(
                                isSuccess: isSuccess,
                                label: item.status.toUpperCase(),
                              ),
                              const SizedBox(width: 16),
                              Expanded(
                                flex: 3,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.outputName.isNotEmpty ? item.outputName : item.originalName,
                                      style: AppTypography.body.copyWith(fontWeight: FontWeight.w600),
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                    const SizedBox(height: 4),
                                    Text(
                                      'From: ${item.originalName}',
                                      style: AppTypography.caption,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ],
                                ),
                              ),
                              Expanded(
                                flex: 2,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      '${item.originalDims} → ${item.outputDims}',
                                      style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600, color: AppColors.primaryNavy),
                                    ),
                                    const SizedBox(height: 2),
                                    Text(
                                      '${item.model} (${item.scale})',
                                      style: AppTypography.caption,
                                    ),
                                  ],
                                ),
                              ),
                              Expanded(
                                flex: 2,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.durationSeconds > 0 ? '${item.durationSeconds.toStringAsFixed(1)}s' : '-',
                                      style: AppTypography.caption.copyWith(fontWeight: FontWeight.w600),
                                    ),
                                    const SizedBox(height: 2),
                                    Text(
                                      item.timestamp,
                                      style: AppTypography.caption,
                                    ),
                                  ],
                                ),
                              ),
                              Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  if (isSuccess && item.outputPath.isNotEmpty) ...[
                                    IconButton(
                                      tooltip: 'Open Output File',
                                      icon: const Icon(Icons.visibility_outlined, size: 18, color: AppColors.primaryBlue),
                                      onPressed: () => state.openFile(item.outputPath),
                                    ),
                                    IconButton(
                                      tooltip: 'Open Folder',
                                      icon: const Icon(Icons.folder_open_outlined, size: 18, color: AppColors.primaryNavy),
                                      onPressed: () => state.openOutputFolder(),
                                    ),
                                  ],
                                  IconButton(
                                    tooltip: 'Delete Log Entry',
                                    icon: const Icon(Icons.close, size: 16, color: AppColors.secondaryText),
                                    onPressed: () => state.deleteHistory(item.id),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        );
                      },
                    ),
            ),
          ),
          ],
        ],
      ),
    );
  }

  Widget _buildVideoHistoryList(AppState state) {
    final vItems = state.videoHistory;
    if (vItems.isEmpty) {
      return const Card(
        child: Center(
          child: Text('No video processing history yet.', style: TextStyle(color: AppColors.secondaryText)),
        ),
      );
    }
    return Card(
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: vItems.length,
        separatorBuilder: (_, __) => const Divider(),
        itemBuilder: (context, idx) {
          final v = vItems[idx];
          final ok = v.status == 'success';
          return ListTile(
            leading: Icon(
              ok ? Icons.check_circle : Icons.error_outline,
              color: ok ? AppColors.successGreen : AppColors.errorRed,
            ),
            title: Text(
              '${v.originalName} → ${v.outputName.isNotEmpty ? v.outputName : v.status.toUpperCase()}',
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5, color: AppColors.primaryNavy),
            ),
            subtitle: Text(
              '${v.originalDims} → ${v.outputDims} • ${v.durationFormatted} @ ${v.fps}fps • ${v.model} (${v.scale}) • ${v.codec} • ${v.processingDurationSeconds.toStringAsFixed(1)}s • ${v.timestamp}',
              style: const TextStyle(fontSize: 12, color: AppColors.secondaryText),
            ),
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (ok && v.outputPath.isNotEmpty)
                  IconButton(
                    tooltip: 'Open Video File',
                    icon: const Icon(Icons.play_circle_outline, color: AppColors.primaryBlue),
                    onPressed: () => state.openFile(v.outputPath),
                  ),
                IconButton(
                  tooltip: 'Delete Entry',
                  icon: const Icon(Icons.close, size: 16, color: AppColors.secondaryText),
                  onPressed: () => state.deleteVideoHistoryItem(v.id),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  void _confirmClearHistory(BuildContext context, AppState state) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Clear Processing History?'),
        content: const Text(
          'This will remove all history log entries. Generated output files will NOT be deleted.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppColors.errorRed),
            onPressed: () {
              Navigator.pop(ctx);
              if (_tabIndex == 1) {
                state.clearVideoHistory();
              } else {
                state.clearAllHistory();
              }
            },
            child: const Text('Clear All', style: TextStyle(color: Colors.white)),
          ),
        ],
      ),
    );
  }
}
