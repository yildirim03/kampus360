<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>campus_boundary</Name>
    <UserStyle>
      <Title>Kampüs Sınırı</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>sau_esentepe_boundary</Name>
          <Title>SAÜ Esentepe Kampüs Sınırı</Title>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#DC2626</CssParameter>
              <CssParameter name="fill-opacity">0.06</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#DC2626</CssParameter>
              <CssParameter name="stroke-width">2.5</CssParameter>
              <CssParameter name="stroke-dasharray">8 4</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
