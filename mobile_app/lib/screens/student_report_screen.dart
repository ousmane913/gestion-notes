// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../api_client.dart';

class StudentReportScreen extends StatefulWidget {
  const StudentReportScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<StudentReportScreen> createState() => _StudentReportScreenState();
}

class _StudentReportScreenState extends State<StudentReportScreen> {
  late Future<Map<String, dynamic>> _report;
  int? _periodId;

  @override
  void initState() {
    super.initState();
    _report = widget.api.get('student/report/');
  }

  Future<void> _selectPeriod(int? id) async {
    setState(() {
      _periodId = id;
      _report = widget.api.get(
        'student/report/',
        queryParameters: id == null ? null : {'period_id': '$id'},
      );
    });
  }

  Future<void> _refresh() async {
    setState(() {
      _report = widget.api.get(
        'student/report/',
        queryParameters: _periodId == null ? null : {'period_id': '$_periodId'},
      );
    });
    await _report;
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Map<String, dynamic>>(
      future: _report,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return _ErreurPage(message: '${snapshot.error}', onRetry: _refresh);
        }
        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final data = snapshot.data!;
        final student = data['student'] as Map<String, dynamic>;
        final periods = (data['periods'] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        final subjects = (data['subjects'] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        final details = (data['details'] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        final selectedId = data['selected_period_id'] as int?;
        final rank = data['rank'] as Map<String, dynamic>?;

        return RefreshIndicator(
          onRefresh: _refresh,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 25,
                        backgroundColor: Theme.of(context)
                            .colorScheme
                            .primaryContainer,
                        child: Icon(
                          Icons.person_rounded,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              student['name'] as String? ?? '',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: Theme.of(context).textTheme.titleMedium
                                  ?.copyWith(fontWeight: FontWeight.w800),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              '${student['classroom']} · ${student['matricule']}',
                              style: TextStyle(
                                color: Colors.blueGrey.shade600,
                                fontSize: 13,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              if (periods.isNotEmpty) ...[
                const SizedBox(height: 16),
                DropdownButtonFormField<int>(
                  isExpanded: true,
                  initialValue: selectedId,
                  decoration: const InputDecoration(
                    labelText: 'Période',
                    prefixIcon: Icon(Icons.calendar_month_outlined),
                  ),
                  items: periods
                      .map(
                        (period) => DropdownMenuItem<int>(
                          value: period['id'] as int,
                          child: Text(
                            '${period['label']} (${period['academic_year']})',
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      )
                      .toList(),
                  onChanged: _selectPeriod,
                ),
              ],
              const SizedBox(height: 18),
              _MoyenneGenerale(
                value: data['general_average'] as String?,
                published: data['published_subject_count'] as int? ?? 0,
                total: subjects.length,
              ),
              if (rank != null) ...[
                const SizedBox(height: 12),
                _RangCard(rank: rank),
              ],
              const SizedBox(height: 22),
              Text(
                'Moyennes par matière',
                style: Theme.of(context).textTheme.titleLarge
                    ?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 10),
              if (subjects.isEmpty)
                const _InfoCard('Aucune matière pour cette période.')
              else
                ...subjects.map((subject) => _MatiereCard(subject: subject)),
              if (details.isNotEmpty) ...[
                const SizedBox(height: 18),
                Text(
                  'Notes publiées',
                  style: Theme.of(context).textTheme.titleLarge
                      ?.copyWith(fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 10),
                ...details.map((detail) => _DetailNoteCard(detail: detail)),
              ],
            ],
          ),
        );
      },
    );
  }
}

class _MoyenneGenerale extends StatelessWidget {
  const _MoyenneGenerale({
    required this.value,
    required this.published,
    required this.total,
  });

  final String? value;
  final int published;
  final int total;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [colors.primary, const Color(0xFF39328A)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(22),
        boxShadow: [
          BoxShadow(
            color: colors.primary.withValues(alpha: .20),
            blurRadius: 18,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Moyenne générale',
                    style: TextStyle(
                      color: Colors.white,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Icon(
                  Icons.auto_graph_rounded,
                  color: Colors.white.withValues(alpha: .85),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Calculée sur $published matière${published == 1 ? '' : 's'} sur $total',
              style: TextStyle(color: Colors.white.withValues(alpha: .82)),
            ),
            const SizedBox(height: 10),
            Text(
              value == null ? '—' : '$value / 20',
              style: const TextStyle(
                color: Colors.white,
                fontSize: 32,
                fontWeight: FontWeight.w800,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _RangCard extends StatelessWidget {
  const _RangCard({required this.rank});

  final Map<String, dynamic> rank;

  @override
  Widget build(BuildContext context) {
    final position = rank['position'] as int;
    final ordinal = position == 1 ? '1er' : '${position}e';
    final tie = rank['ex_aequo'] == true ? ' · ex æquo' : '';
    final provisional = rank['provisoire'] == true;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Row(
          children: [
            const Icon(Icons.emoji_events_outlined, color: Color(0xFFB45309)),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Rang dans la classe',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    'Sur ${rank['effectif']}${provisional ? ' · provisoire' : ''}',
                    style: TextStyle(
                      color: Colors.blueGrey.shade700,
                      fontSize: 13,
                    ),
                  ),
                ],
              ),
            ),
            Text(
              '$ordinal$tie',
              style: Theme.of(context).textTheme.titleLarge
                  ?.copyWith(fontWeight: FontWeight.w800),
            ),
          ],
        ),
      ),
    );
  }
}

class _MatiereCard extends StatelessWidget {
  const _MatiereCard({required this.subject});

  final Map<String, dynamic> subject;

  @override
  Widget build(BuildContext context) {
    final status = subject['status'] as String;
    final count = subject['published_count'] as int;
    final total = subject['evaluation_count'] as int;
    final isComplete = status == 'complete';
    final isWaiting = status == 'attente';
    final label = isComplete
        ? 'Moyenne complète'
        : isWaiting
        ? 'En attente de publication'
        : 'Moyenne provisoire';
    final color = isComplete
        ? const Color(0xFF047857)
        : isWaiting
        ? const Color(0xFF64748B)
        : const Color(0xFFB45309);
    final value = subject['average'] as String?;

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    subject['subject'] as String,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                Text('Coef. ${subject['coefficient']}'),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Text(
                  value == null ? '—' : '$value / 20',
                  style: Theme.of(context).textTheme.titleMedium
                      ?.copyWith(fontWeight: FontWeight.w800),
                ),
                const Spacer(),
                Flexible(
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: .10),
                      borderRadius: BorderRadius.circular(30),
                    ),
                    child: Text(
                      label,
                      textAlign: TextAlign.center,
                      style: TextStyle(color: color, fontSize: 12),
                    ),
                  ),
                ),
              ],
            ),
            if (status == 'provisoire') ...[
              const SizedBox(height: 8),
              Text(
                '$count évaluation${count == 1 ? '' : 's'} publiée${count == 1 ? '' : 's'} sur $total',
                style: TextStyle(color: Colors.blueGrey.shade700, fontSize: 13),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _DetailNoteCard extends StatelessWidget {
  const _DetailNoteCard({required this.detail});

  final Map<String, dynamic> detail;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        title: Text(
          detail['subject'] as String,
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        subtitle: Text('${detail['type']} · ${detail['date']}'),
        trailing: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 130),
          child: Text(
            detail['value'] as String,
            textAlign: TextAlign.end,
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
        ),
      ),
    );
  }
}

class _InfoCard extends StatelessWidget {
  const _InfoCard(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(padding: const EdgeInsets.all(18), child: Text(message)),
    );
  }
}

class _ErreurPage extends StatelessWidget {
  const _ErreurPage({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(24),
      children: [
        const SizedBox(height: 50),
        const Icon(Icons.cloud_off_outlined, size: 44),
        const SizedBox(height: 14),
        Text(message, textAlign: TextAlign.center),
        const SizedBox(height: 14),
        FilledButton(onPressed: onRetry, child: const Text('Réessayer')),
      ],
    );
  }
}
