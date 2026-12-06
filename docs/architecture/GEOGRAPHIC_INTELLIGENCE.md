# Geographic intelligence

The geographic workspace displays the authorized synthetic facility projection for the selected source and period. The server scopes the registry and operational observations. The map receives those results in memory. Its governorate selector narrows this visible set for browsing. A facility selection opens the period-specific KPI preview and can be carried into Facility 360°. An absent occupancy is displayed as unavailable. Facilities without a usable coordinate remain selectable from the list.

## Offline cartography

The shipped vector is the Egypt exterior ring from Natural Earth **1:110m Admin 0 Countries v5.1.2** (record ADM0_A3 EGY). It has 44 vertices including closure. For reproduction, extract that ring from the pinned source, transform longitude to x = (longitude − 24) × 36 and latitude to y = (33 − latitude) × 40, then round projected coordinates to one decimal. The component applies the same transform to marker coordinates on a 500 × 500 canvas. The map supports bounded zoom, drag and four directional buttons. The accessible list offers the same selection and profile actions without map interaction.

Natural Earth distributes its map data in the public domain. Attribution appears on the map. The generalized boundary serves orientation at country scale. The application bundles the outline and renders it with SVG and native buttons. This avoids an online tile service, network disclosure of user activity and a map library dependency. Region labels come from the scoped synthetic registry. No administrative boundaries or facility coordinates are inferred from the outline. [Pinned source GeoJSON](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_admin_0_countries.geojson) · [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/)

## Future authorized registry import

For each proposed institutional location, require a stable master identifier, approved source reference and effective date, explicit latitude/longitude in WGS84 decimal degrees and independent verification status. Validate legal coordinate ranges, country containment, duplicate identifiers, coordinate provenance and actor authorization in a staging process. Hold unresolved locations for human review. An approved version may then be published through a separate institutional registry workflow. Unknown coordinates stay absent. This release uses synthetic entries only.

## Verification

The geographic component tests exercise regional filtering, missing-coordinate list access, keyboard marker selection, zoom and contextual profile navigation. Server-side authorization and release-level browser checks are covered in the associated security and functional reviews.
