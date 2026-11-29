// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../api_client.dart';
import '../widgets/app_page_header.dart';

const _resourceLabels = <String, String>{
  'programs': 'Filières',
  'classes': 'Classes',
  'periods': 'Périodes',
  'subjects': 'Matières',
  'teachers': 'Enseignants',
  'students': 'Étudiants',
  'assignments': 'Affectations',
  'evaluation_types': 'Types d’évaluation',
};

class AdminManagementScreen extends StatefulWidget {
  const AdminManagementScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<AdminManagementScreen> createState() => _AdminManagementScreenState();
}

class _AdminManagementScreenState extends State<AdminManagementScreen> {
  late Future<Map<String, dynamic>> _data;
  String _resource = 'students';

  @override
  void initState() {
    super.initState();
    _data = _load();
  }

  Future<Map<String, dynamic>> _load() async {
    final response = await widget.api.get('admin/data/');
    return response['resources'] as Map<String, dynamic>;
  }

  Future<void> _reload() async {
    setState(() => _data = _load());
    await _data;
  }

  Future<void> _edit(
    Map<String, dynamic> resources, {
    Map<String, dynamic>? record,
  }) async {
    final changed = await Navigator.of(context).push<bool>(
      MaterialPageRoute(
        builder: (_) => _AdminResourceForm(
          api: widget.api,
          resource: _resource,
          resources: resources,
          record: record,
        ),
      ),
    );
    if (changed == true && mounted) await _reload();
  }

  Future<void> _delete(Map<String, dynamic> record) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Supprimer cette donnée ?'),
        content: const Text(
          'Cette action est définitive. Les données utilisées par des dossiers scolaires ne pourront pas être supprimées.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Supprimer'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    try {
      final response = await widget.api.post('admin/data/$_resource/', {
        'action': 'delete',
        'id': record['id'],
      });
      _notify(response['message'] as String? ?? 'Donnée supprimée.');
      await _reload();
    } on ApiException catch (error) {
      _notify(error.message);
    }
  }

  void _notify(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Map<String, dynamic>>(
      future: _data,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return _ManagementError(
            message: '${snapshot.error}',
            onRetry: _reload,
          );
        }
        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final resources = snapshot.data!;
        final records = (resources[_resource] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        return RefreshIndicator(
          onRefresh: _reload,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            children: [
              const AppPageHeader(
                eyebrow: 'ADMINISTRATION',
                title: 'Données scolaires',
                subtitle: 'Consultez les inscriptions, les classes et les affectations.',
                icon: Icons.storage_rounded,
              ),
              const SizedBox(height: 14),
              SizedBox(
                height: 44,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  children: _resourceLabels.entries.map((entry) {
                    return Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(entry.value),
                        selected: _resource == entry.key,
                        onSelected: (_) =>
                            setState(() => _resource = entry.key),
                      ),
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '${_resourceLabels[_resource]} · ${records.length}',
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.titleMedium
                          ?.copyWith(fontWeight: FontWeight.w800),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton.tonalIcon(
                    style: FilledButton.styleFrom(
                      minimumSize: const Size(0, 44),
                    ),
                    onPressed: () => _edit(resources),
                    icon: const Icon(Icons.add),
                    label: const Text('Ajouter'),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              if (records.isEmpty)
                const Card(
                  child: Padding(
                    padding: EdgeInsets.all(18),
                    child: Text('Aucune donnée dans cette rubrique.'),
                  ),
                )
              else
                ...records.map(
                  (record) => Card(
                    margin: const EdgeInsets.only(bottom: 9),
                    child: ListTile(
                      contentPadding: const EdgeInsets.fromLTRB(16, 6, 8, 6),
                      title: Text(
                        _recordTitle(record),
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      subtitle: Padding(
                        padding: const EdgeInsets.only(top: 5),
                        child: Text(_recordSubtitle(record)),
                      ),
                      trailing: PopupMenuButton<String>(
                        tooltip: 'Actions',
                        onSelected: (action) {
                          if (action == 'edit') {
                            _edit(resources, record: record);
                          } else {
                            _delete(record);
                          }
                        },
                        itemBuilder: (context) => [
                          const PopupMenuItem(
                            value: 'edit',
                            child: ListTile(
                              leading: Icon(Icons.edit_outlined),
                              title: Text('Modifier'),
                            ),
                          ),
                          if (_resource != 'teachers' &&
                              _resource != 'students')
                            const PopupMenuItem(
                              value: 'delete',
                              child: ListTile(
                                leading: Icon(Icons.delete_outline),
                                title: Text('Supprimer'),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              const SizedBox(height: 12),
              const Text(
                'Les effectifs correspondent à la valeur déclarée par l’administration. Les inscriptions réelles sont affichées séparément.',
                style: TextStyle(color: Colors.blueGrey),
              ),
            ],
          ),
        );
      },
    );
  }

  String _recordTitle(Map<String, dynamic> record) {
    return switch (_resource) {
      'programs' => record['name'] as String,
      'classes' => record['name'] as String,
      'periods' => record['label'] as String,
      'subjects' => record['title'] as String,
      'teachers' => record['name'] as String,
      'students' => record['name'] as String,
      'assignments' => record['teacher_name'] as String,
      _ => record['label'] as String,
    };
  }

  String _recordSubtitle(Map<String, dynamic> record) {
    return switch (_resource) {
      'programs' => '${record['class_count']} classe(s)',
      'classes' =>
        '${record['program_name']} · ${record['enrolled_count']} inscrit(s) / ${record['headcount'] ?? 'effectif non renseigné'}',
      'periods' =>
        '${record['academic_year']} · ${record['start_date']} → ${record['end_date']}',
      'subjects' =>
        '${record['class_name']} · ${record['period_label']} · coef. ${record['coefficient']} · ${(record['teacher_names'] as List<dynamic>).join(', ').ifEmpty('Aucun enseignant')}',
      'teachers' =>
        '${record['email']} · ${record['assignment_count']} matière(s) · ${record['active'] == true ? 'Actif' : 'Désactivé'}',
      'students' =>
        '${record['matricule']} · ${record['class_name']} · ${record['program_name']} · ${record['active'] == true ? 'Actif' : 'Désactivé'}',
      'assignments' =>
        '${record['subject_name']} · ${record['class_name']} · ${record['period_label']}',
      _ => '',
    };
  }
}

class _AdminResourceForm extends StatefulWidget {
  const _AdminResourceForm({
    required this.api,
    required this.resource,
    required this.resources,
    this.record,
  });

  final MobileApi api;
  final String resource;
  final Map<String, dynamic> resources;
  final Map<String, dynamic>? record;

  @override
  State<_AdminResourceForm> createState() => _AdminResourceFormState();
}

class _AdminResourceFormState extends State<_AdminResourceForm> {
  final _formKey = GlobalKey<FormState>();
  final Map<String, TextEditingController> _controllers = {};
  final Map<String, int?> _selections = {};
  bool _active = true;
  bool _busy = false;

  bool get _editing => widget.record != null;

  @override
  void initState() {
    super.initState();
    for (final field in _fields) {
      if (field.kind == 'text' ||
          field.kind == 'number' ||
          field.kind == 'date') {
        final value = widget.record?[field.key];
        _controllers[field.key] = TextEditingController(
          text: value == null ? '' : '$value',
        );
      } else if (field.kind == 'select') {
        _selections[field.key] = widget.record?[field.key] as int?;
      }
    }
    _active = widget.record?['active'] as bool? ?? true;
  }

  @override
  void dispose() {
    for (final controller in _controllers.values) {
      controller.dispose();
    }
    super.dispose();
  }

  List<_FormFieldSpec> get _fields {
    final all = switch (widget.resource) {
      'programs' => const [_FormFieldSpec('name', 'Nom de la filière')],
      'classes' => const [
        _FormFieldSpec('name', 'Nom de la classe'),
        _FormFieldSpec(
          'program_id',
          'Filière',
          kind: 'select',
          source: 'programs',
        ),
        _FormFieldSpec(
          'headcount',
          'Effectif déclaré',
          kind: 'number',
          optional: true,
        ),
      ],
      'periods' => const [
        _FormFieldSpec('label', 'Libellé'),
        _FormFieldSpec('academic_year', 'Année universitaire'),
        _FormFieldSpec('start_date', 'Date de début', kind: 'date'),
        _FormFieldSpec('end_date', 'Date de fin', kind: 'date'),
      ],
      'subjects' => const [
        _FormFieldSpec('title', 'Intitulé'),
        _FormFieldSpec('coefficient', 'Coefficient', kind: 'number'),
        _FormFieldSpec('class_id', 'Classe', kind: 'select', source: 'classes'),
        _FormFieldSpec(
          'period_id',
          'Période',
          kind: 'select',
          source: 'periods',
        ),
      ],
      'teachers' => [
        if (!_editing) const _FormFieldSpec('username', 'Identifiant'),
        const _FormFieldSpec('first_name', 'Prénom'),
        const _FormFieldSpec('last_name', 'Nom'),
        const _FormFieldSpec('email', 'Adresse e-mail'),
        if (!_editing)
          const _FormFieldSpec('password', 'Mot de passe', kind: 'password'),
      ],
      'students' => [
        const _FormFieldSpec('first_name', 'Prénom'),
        const _FormFieldSpec('last_name', 'Nom'),
        const _FormFieldSpec('email', 'Adresse e-mail'),
        const _FormFieldSpec('matricule', 'Matricule'),
        const _FormFieldSpec(
          'class_id',
          'Classe',
          kind: 'select',
          source: 'classes',
        ),
        if (!_editing)
          const _FormFieldSpec('password', 'Mot de passe', kind: 'password'),
      ],
      'assignments' => const [
        _FormFieldSpec(
          'teacher_id',
          'Enseignant',
          kind: 'select',
          source: 'teachers',
        ),
        _FormFieldSpec(
          'subject_id',
          'Matière',
          kind: 'select',
          source: 'subjects',
        ),
      ],
      _ => const [_FormFieldSpec('label', 'Libellé')],
    };
    return all;
  }

  String get _title =>
      '${_editing ? 'Modifier' : 'Ajouter'} ${_resourceLabels[widget.resource]!.toLowerCase()}';

  List<Map<String, dynamic>> _options(String source) =>
      (widget.resources[source] as List<dynamic>).cast<Map<String, dynamic>>();

  String _optionLabel(String source, Map<String, dynamic> option) {
    return switch (source) {
      'programs' => option['name'] as String,
      'classes' => '${option['name']} — ${option['program_name']}',
      'periods' => '${option['label']} — ${option['academic_year']}',
      'teachers' => '${option['name']} (${option['username']})',
      'subjects' => '${option['title']} — ${option['class_name']}',
      _ => '${option['name'] ?? option['label'] ?? ''}',
    };
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final data = <String, dynamic>{};
    for (final field in _fields) {
      if (field.kind == 'select') {
        final value = _selections[field.key];
        if (value == null && !field.optional) {
          _notify('Sélectionne ${field.label.toLowerCase()}.');
          return;
        }
        data[field.key] = value;
      } else {
        final value = _controllers[field.key]!.text.trim();
        if (field.kind == 'number' && value.isNotEmpty) {
          data[field.key] = num.tryParse(value.replaceAll(',', '.')) ?? value;
        } else if (field.kind != 'password' || value.isNotEmpty) {
          data[field.key] = value;
        }
      }
    }
    if (_editing &&
        (widget.resource == 'teachers' || widget.resource == 'students')) {
      data['active'] = _active;
    }
    setState(() => _busy = true);
    try {
      final response = await widget.api.post('admin/data/${widget.resource}/', {
        'action': _editing ? 'update' : 'create',
        if (_editing) 'id': widget.record!['id'],
        'data': data,
      });
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(response['message'] as String? ?? 'Enregistré.'),
          ),
        );
        Navigator.of(context).pop(true);
      }
    } on ApiException catch (error) {
      _notify(error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _notify(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_title)),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            for (final field in _fields) ...[
              _buildField(field),
              const SizedBox(height: 14),
            ],
            if (_editing &&
                (widget.resource == 'teachers' ||
                    widget.resource == 'students'))
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Compte actif'),
                value: _active,
                onChanged: (value) => setState(() => _active = value),
              ),
            const SizedBox(height: 10),
            FilledButton.icon(
              onPressed: _busy ? null : _submit,
              icon: _busy
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: Text(_busy ? 'Enregistrement…' : 'Enregistrer'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildField(_FormFieldSpec field) {
    if (field.kind == 'select') {
      final options = _options(field.source!);
      final current = _selections[field.key];
      final selected = options.any((item) => item['id'] == current)
          ? current
          : null;
      return DropdownButtonFormField<int>(
        isExpanded: true,
        initialValue: selected,
        decoration: InputDecoration(labelText: field.label),
        items: options
            .map(
              (option) => DropdownMenuItem<int>(
                value: option['id'] as int,
                child: Text(
                  _optionLabel(field.source!, option),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            )
            .toList(),
        onChanged: options.isEmpty
            ? null
            : (value) => setState(() => _selections[field.key] = value),
        validator: field.optional || options.isEmpty
            ? null
            : (value) => value == null ? 'Sélection obligatoire.' : null,
      );
    }
    return TextFormField(
      controller: _controllers[field.key],
      obscureText: field.kind == 'password',
      keyboardType: field.kind == 'number'
          ? const TextInputType.numberWithOptions(decimal: true)
          : field.key == 'email'
          ? TextInputType.emailAddress
          : TextInputType.text,
      decoration: InputDecoration(
        labelText: field.label,
        hintText: field.kind == 'date' ? 'AAAA-MM-JJ' : null,
      ),
      validator: (value) {
        if (field.optional && (value == null || value.trim().isEmpty)) {
          return null;
        }
        if (value == null || value.trim().isEmpty) {
          return 'Ce champ est obligatoire.';
        }
        if (field.kind == 'date' &&
            !RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(value.trim())) {
          return 'Utilise le format AAAA-MM-JJ.';
        }
        if (field.kind == 'number' &&
            num.tryParse(value.trim().replaceAll(',', '.')) == null) {
          return 'Saisis un nombre valide.';
        }
        return null;
      },
    );
  }
}

class _FormFieldSpec {
  const _FormFieldSpec(
    this.key,
    this.label, {
    this.kind = 'text',
    this.source,
    this.optional = false,
  });

  final String key;
  final String label;
  final String kind;
  final String? source;
  final bool optional;
}

class _ManagementError extends StatelessWidget {
  const _ManagementError({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.cloud_off_outlined, size: 42),
            const SizedBox(height: 12),
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            FilledButton(onPressed: onRetry, child: const Text('Réessayer')),
          ],
        ),
      ),
    );
  }
}

extension on String {
  String ifEmpty(String fallback) => isEmpty ? fallback : this;
}
