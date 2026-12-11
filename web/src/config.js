export const REPO_URL = 'https://github.com/alitalhagezgin/nyc-airbnb-prices'
export const BASEMAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'
export const DATA_URL = `${import.meta.env.BASE_URL}data`

export const INITIAL_VIEW = { longitude: -73.94, latitude: 40.71, zoom: 10.2 }

// Sequential blue ramp (light -> dark = cheap -> expensive).
// Points start at a mid step so the cheapest class stays visible on the light basemap.
export const POINT_RAMP = ['#84b9f3', '#519ced', '#2370cd', '#1757ac', '#0e3d7e']
export const FILL_RAMP = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']
export const NO_DATA = '#e4e4e4'
export const MIN_LISTINGS_FOR_MEDIAN = 5

// Diverging poles for "pushes price up / down"
export const UP = '#d64545'
export const DOWN = '#2370cd'
