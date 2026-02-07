class DashboardStats {
  final int users;
  final int reports;
  final int datasets;
  final List<Contributor> topContributors;
  final List<Contributor> topReporters;

  DashboardStats({
    required this.users,
    required this.reports,
    required this.datasets,
    required this.topContributors,
    required this.topReporters,
  });

  factory DashboardStats.fromJson(Map<String, dynamic> json) {
    return DashboardStats(
      users: json['users'] ?? 0,
      reports: json['reports'] ?? 0,
      datasets: json['datasets'] ?? 0,
      topContributors: (json['top_contributors'] as List?)
              ?.map((c) => Contributor.fromJson(c))
              .toList() ??
          [],
      topReporters: (json['top_reporters'] as List?)
              ?.map((r) => Contributor.fromJson(r))
              .toList() ??
          [],
    );
  }
}

class Contributor {
  final String fullName;
  final int count;

  Contributor({
    required this.fullName,
    required this.count,
  });

  factory Contributor.fromJson(Map<String, dynamic> json) {
    if (json.containsKey('full_name')) {
      return Contributor(
        fullName: json['full_name'] as String? ?? '',
        count: json['count'] as int? ?? 0,
      );
    }

    final dynamic raw = json;
    if (raw is List && raw.length >= 2) {
      final dynamic name = raw[0];
      final dynamic cnt = raw[1];
      return Contributor(
        fullName: name is String ? name : name?.toString() ?? '',
        count: cnt is int ? cnt : int.tryParse(cnt.toString()) ?? 0,
      );
    }

    return Contributor(fullName: '', count: 0);
  }
}
