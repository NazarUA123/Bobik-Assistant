const messages = {
  not_configured: 'El proveedor seleccionado no está configurado. Revisa Ajustes y guarda la configuración.',
  api_key_missing: 'No hay una API key guardada. Introdúcela en Ajustes y pulsa Guardar configuración.',
  model_not_selected: 'Falta seleccionar un modelo en Ajustes.',
  credential_unavailable: 'Windows no pudo recuperar la credencial guardada. Inicia BOBIK con tu sesión habitual de Windows.',
}
export function errorMessage(detail, status) {
  return typeof detail === 'string'
    ? messages[detail] || detail
    : 'Revisa los campos de la configuración (' + status + ')'
}
