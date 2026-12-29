"""Run in QGIS 3.44 Python console with mgk_v2.qgz open. Saves a sibling project, not the original."""
from pathlib import Path
from qgis.core import (QgsProject, QgsAttributeEditorContainer, QgsAttributeEditorField,
                       QgsAttributeEditorRelation, QgsEditorWidgetSetup, Qgis)

LAYOUTS = {
 'survey': [('Survey', 'cruise_number vessel_code region_code comments', ['video_transect'])],
 'video_transect': [
 ('Station', 'survey_uuid station_id p_number attempt_number toktlogger_event rov_code transponder_code other_transponder laser_distance_cm', []),
 ('Position and time', 'start_datetime end_datetime position_source_code position_accuracy_code start_accuracy_m end_accuracy_m technical_assessment', ['station_point']),
 ('Physical environment', 'major_type_code substrate_stability_code light_regime_code exposure_code fine_material_code', ['line_substrate']),
 ('Ecosystem', 'biological_cover_code megafauna_density_code fish_abundance_code heterogeneity_code red_list_status_code red_listed_species_name other_ecosystem_function ecosystem_comments', ['line_ecosystem_function']),
 ('Species composition', 'dominant_taxon_code other_taxon_text dominant_taxon_percent secondary_taxon_code other_secondary_taxon_text', []),
 ('Human impact', '', ['line_impact']),
 ('Samples and media', 'biological_count biological_comments geological_count geological_comments edna_count edna_comments biigle_frames', ['line_attachment']),
 ('Review', 'general_comments classification_version record_status', []),
 ],
 'station_point': [('Position', 'position_role depth_m accuracy_m observed_at', [])],
 'line_substrate': [('Substrate', 'code', [])],
 'line_ecosystem_function': [('Function', 'code', [])],
 'line_impact': [('Impact', 'impact_code severity_code', [])],
 'line_attachment': [('Attachment', 'relative_path source_url media_type', [])],
 'line_ngu_interpretation': [('Interpretation', 'transect_uuid sediment_code method interpreted_by interpreted_at source_version comments', [])],
}
ALIASES = {'survey_uuid':'Survey','transect_uuid':'Transect','p_number':'P number','rov_code':'ROV platform','toktlogger_event':'Toktlogger event','edna_count':'eDNA samples','edna_comments':'eDNA comments','biigle_frames':'BIIGLE frames','dominant_taxon_percent':'Dominant taxon (%)','laser_distance_cm':'Laser distance (cm)','code':'Category','fine_material_code':'Fine material content'}

def main():
    p=QgsProject.instance()
    source=Path(p.fileName())
    if source.name not in ('mgk_v2.qgz','mgk_v2_forms.qgz') or not source.is_file():
        raise RuntimeError('Open the generated mgk_v2.qgz project first.')
    target=source.with_name('mgk_v2_forms.qgz')
    if target.exists(): raise FileExistsError(str(target))
    layers={}
    for name in LAYOUTS:
        matches=p.mapLayersByName(name)
        if len(matches)!=1 or not matches[0].isValid(): raise RuntimeError('Missing or ambiguous layer: '+name)
        layers[name]=matches[0]
    # Validate all fields and relations before modifying any form.
    for name,tabs in LAYOUTS.items():
        for title,fields,children in tabs:
            for field in fields.split():
                if layers[name].fields().indexFromName(field)<0: raise RuntimeError(name+'.'+field)
            for child in children:
                r=p.relationManager().relation('rel_'+child)
                if not r.isValid() or r.referencedLayerId()!=layers[name].id() or r.referencingLayerId()!=layers[child].id(): raise RuntimeError('Invalid relation: '+child)
    for name,tabs in LAYOUTS.items():
        layer=layers[name]; cfg=layer.editFormConfig(); cfg.clearTabs()
        cfg.setLayout(Qgis.AttributeFormLayout.DragAndDrop)
        root=cfg.invisibleRootContainer()
        for title,fields,children in tabs:
            tab=QgsAttributeEditorContainer(title,root)
            tab.setType(Qgis.AttributeEditorContainerType.Tab)
            tab.setColumnCount(1)
            for field in fields.split():
                idx=layer.fields().indexFromName(field)
                alias=ALIASES.get(field,field.removesuffix('_code').replace('_',' ').capitalize())
                layer.setFieldAlias(idx,alias)
                tab.addChildElement(QgsAttributeEditorField(field,idx,tab))
                if field.endswith('comments') or field in ('technical_assessment','comments'):
                    layer.setEditorWidgetSetup(idx,QgsEditorWidgetSetup('TextEdit',{'IsMultiline':True,'UseHtml':False}))
            for child in children:
                elem=QgsAttributeEditorRelation('rel_'+child,tab)
                tab.addChildElement(elem)
            cfg.addTab(tab)
        # Preserve UUID defaults and existing lookup widgets; hide technical fields by omission.
        for field in ('fid','point_uuid','transect_uuid','survey_uuid','source_kobo_id','source_kobo_uuid','source_form_version'):
            idx=layer.fields().indexFromName(field)
            if idx>=0 and not (name=='video_transect' and field=='survey_uuid') and not (name=='line_ngu_interpretation' and field=='transect_uuid'):
                cfg.setReadOnly(idx,True)
        if name=='line_ngu_interpretation':
            idx=layer.fields().indexFromName('transect_uuid')
            layer.setEditorWidgetSetup(idx,QgsEditorWidgetSetup('RelationReference',{'Relation':'rel_line_ngu_interpretation','AllowNULL':False}))
        layer.setEditFormConfig(cfg)
        print('PASS: form',name,flush=True)
    p.setFileName(str(target))
    if not p.write():
        p.setFileName(str(source)); raise RuntimeError('Project write failed')
    print('PASS: saved',target,flush=True)

if __name__=='__main__': main()
