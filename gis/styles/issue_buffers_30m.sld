<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>issue_buffers_30m</Name>
    <UserStyle>
      <Title>30 Metre Metrik Tampon Bölge</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>buffer_30m</Name>
          <Title>30 m Etki / Benzerlik Tamponu</Title>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#EF4444</CssParameter>
              <CssParameter name="fill-opacity">0.18</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#B91C1C</CssParameter>
              <CssParameter name="stroke-width">1.5</CssParameter>
              <CssParameter name="stroke-dasharray">4 3</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
