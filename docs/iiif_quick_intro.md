# Korte introductie IIIF en de Presentation API v3

This is a very short introduction on how the Presentation API from IIIF relates to this project. 
For more information, visit the IIIF website and [Presentation API](https://iiif.io/api/presentation/3.0/) documentation.
For aid on the use of iiif-prezi3, the IIIF site has some [code samples](https://iiif.io/api/cookbook/recipe/code/) or you can check iiif-prezi3's [code reference](https://iiif-prezi.github.io/iiif-prezi3/code/.

In your digital museum collection you have: entities (EG, minerals, paintings) and files of items (EG, images, videos, pdfs).
Below, we quickly introduce the IIIF Presentation API datamodel and how this relates to your museum collection. 

[IIIF](https://iiif.io/) is a method of keeping archive data (of museums mostly). 
Heritage uses the Presentation API v3 for showing data on the site, please read this through before starting fully and consult the schema here for validation. 
Keep in mind the data model shown below:

<img alt="Presentation API v3 data model" src="https://iiif.io/api/assets/images/data-model.png" width="60%"/>

Inits simplest form, the following 1-to-1 relation can be drawn. 
So, for example, you have one manifest per item in the 'physical' collection (like one mineral stone). 

| Your digital museum                       | Presentation API       |
|-------------------------------------------|------------------------|
| Collection                                | Collection             |
| Entity                                    | Manifest               |
| Showing files of entity (e.g. image, pdf) | Canvas to content      |

There are requirements for these datatypes that can be found [here](https://iiif.io/api/presentation/3.0/#a-summary-of-property-requirements) as a summary, but this should be done mostly by the codebase as well.

