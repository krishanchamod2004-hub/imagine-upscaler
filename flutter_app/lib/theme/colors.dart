import 'package:flutter/material.dart';

class AppColors {
  // Core studio surfaces
  static const Color background = Color(0xFFF4F7FC);
  static const Color white = Color(0xFFFFFFFF);
  static const Color inputBackground = Color(0xFFF8FAFC);
  static const Color sidebarBackground = Color(0xFFFFFFFF);
  static const Color previewSurface = Color(0xFFEEF2F7);

  // Brand & accents
  static const Color primaryNavy = Color(0xFF192957);
  static const Color primaryBlue = Color(0xFF4969E8);
  static const Color secondaryBlue = Color(0xFF5876F0);
  static const Color purpleAccent = Color(0xFF8278E9);

  // Text hierarchy
  static const Color secondaryText = Color(0xFF64748B);
  static const Color mutedText = Color(0xFF94A3B8);

  // Borders & interaction states
  static const Color border = Color(0xFFE2E8F0);
  static const Color divider = Color(0xFFE2E8F0);
  static const Color hoverBlue = Color(0xFFEEF2FF);
  static const Color cardShadow = Color(0x0D192957);

  // Semantic states
  static const Color successGreen = Color(0xFF00AD83);
  static const Color warningOrange = Color(0xFFED8936);
  static const Color errorRed = Color(0xFFE53E3E);

  // Checkerboard for transparent PNG previews
  static const Color checkerLight = Color(0xFFF8FAFC);
  static const Color checkerDark = Color(0xFFE2E8F0);

  // Brand gradients
  static const LinearGradient primaryGradient = LinearGradient(
    colors: [primaryBlue, purpleAccent],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient heroGradient = LinearGradient(
    colors: [primaryNavy, primaryBlue],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient cardAccentGradient = LinearGradient(
    colors: [Color(0xFFEEF2FF), Color(0xFFF5F3FF)],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );
}
