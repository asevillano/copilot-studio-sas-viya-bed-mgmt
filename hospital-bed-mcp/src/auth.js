import { createRemoteJWKSet, jwtVerify } from 'jose';

export const REQUIRED_SCOPE = 'Beds.Read';
export const REQUIRED_ROLE = 'Camas.Lector';

export class AuthorizationError extends Error {}

/** @param {NodeJS.ProcessEnv} env */
export function loadConfig(env) {
  for (const name of ['ENTRA_TENANT_ID', 'ENTRA_API_CLIENT_ID', 'PUBLIC_BASE_URL']) {
    if (!env[name]) throw new Error(`Falta ${name}. No existe modo sin autenticacion.`);
  }
  const tenant = env.ENTRA_TENANT_ID ?? '';
  const audience = env.ENTRA_API_CLIENT_ID ?? '';
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if (!uuid.test(tenant) || !uuid.test(audience)) throw new Error('IDs Entra no validos.');
  const baseUrl = new URL(env.PUBLIC_BASE_URL ?? '');
  if (baseUrl.protocol !== 'https:' && baseUrl.hostname !== 'localhost') throw new Error('Se requiere HTTPS.');
  return { tenant, audience, baseUrl: baseUrl.origin };
}

/**
 * Delegated v2 tokens only: the scope proves the agent acts for the user,
 * the app role proves that user was granted access to the demo.
 * @param {ReturnType<typeof loadConfig>} config
 * @param {Parameters<typeof jwtVerify>[1]} [key]
 */
export function createVerifier(config, key) {
  const issuer = `https://login.microsoftonline.com/${config.tenant}/v2.0`;
  const jwks = key ?? createRemoteJWKSet(new URL(`https://login.microsoftonline.com/${config.tenant}/discovery/v2.0/keys`));
  /** @param {string} token */
  return async token => {
    const { payload } = await jwtVerify(token, jwks, {
      issuer, audience: [config.audience, `api://${config.audience}`], algorithms: ['RS256'],
      requiredClaims: ['exp', 'iat', 'oid', 'tid'], clockTolerance: 60,
    });
    if (payload.tid !== config.tenant || payload.ver !== '2.0') throw new Error('Tenant o version de token no validos.');
    if (typeof payload.scp !== 'string' || !payload.scp.split(' ').includes(REQUIRED_SCOPE)) {
      throw new AuthorizationError(`Se requiere el permiso delegado ${REQUIRED_SCOPE}.`);
    }
    if (!Array.isArray(payload.roles) || !payload.roles.includes(REQUIRED_ROLE)) {
      throw new AuthorizationError(`El usuario no tiene asignado el rol ${REQUIRED_ROLE}.`);
    }
    return payload;
  };
}
