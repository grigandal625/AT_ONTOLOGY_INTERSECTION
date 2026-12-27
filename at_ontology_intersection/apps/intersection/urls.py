from django.urls import path

from at_ontology_intersection.apps.intersection.views import OntologyModelViewSet
from at_ontology_intersection.apps.intersection.views import OntologyViewSet
from at_ontology_intersection.apps.intersection.views import OperationsViewSet
from at_ontology_intersection.apps.intersection.views import IntersectionModelSettingsViewSet
from at_ontology_intersection.apps.intersection.views import VertexTypePropertiesView
from at_ontology_intersection.utils.routers import DefaultRouter

router = DefaultRouter()
router.register(r"model-settings", IntersectionModelSettingsViewSet, basename="model-settings")
router.register(r"ontology-models", OntologyModelViewSet, basename="ontology-models")
router.register(r"ontologies", OntologyViewSet, basename="ontologies")

preview_view = OperationsViewSet.as_view({"post": "preview"})
save_view = OperationsViewSet.as_view({"post": "save_result"})

urlpatterns = [
    path(
        "ontology-models/<uuid:model_id>/vertex-types/<uuid:type_id>/properties/",
        VertexTypePropertiesView.as_view(),
        name="vertex-type-properties",
    ),
    path("preview/", preview_view, name="preview"),
    path("save/", save_view, name="save"),
    *router.urls,
]
