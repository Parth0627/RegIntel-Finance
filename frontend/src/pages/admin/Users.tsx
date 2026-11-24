import React from 'react';
import { Users as UsersIcon, Shield, Lock, Clock } from 'lucide-react';

export const AdminUsersPage: React.FC = () => {
  return (
    <div className="p-8 max-w-4xl mx-auto w-full space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-text">User & Role Management</h1>
        <p className="text-xs text-text-muted mt-1">
          Role-based access control, operator provisioning, and organization membership.
        </p>
      </div>

      <div className="p-12 rounded border border-border bg-surface-raised text-center space-y-4 shadow-2xs">
        <div className="w-12 h-12 rounded-full bg-primary-soft text-primary flex items-center justify-center mx-auto">
          <UsersIcon className="w-6 h-6" />
        </div>

        <div>
          <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-surface border border-border text-primary font-semibold uppercase">
            Phase 2 Roadmap Feature
          </span>
          <h2 className="text-base font-bold text-text mt-2">
            User Administration & Provisioning Coming Soon
          </h2>
          <p className="text-xs text-text-muted mt-1.5 max-w-md mx-auto leading-relaxed">
            In Module 2, administrators will be able to invite organization members, assign analytical tiers, audit active sessions, and configure SSO/SAML integrations.
          </p>
        </div>

        <div className="pt-4 grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-lg mx-auto text-left text-xs">
          <div className="p-3 rounded border border-border bg-surface space-y-1">
            <div className="flex items-center space-x-1.5 font-medium text-text">
              <Shield className="w-3.5 h-3.5 text-primary" />
              <span>RBAC Matrix</span>
            </div>
            <p className="text-[11px] text-text-muted">Customer vs Operator role assignments</p>
          </div>

          <div className="p-3 rounded border border-border bg-surface space-y-1">
            <div className="flex items-center space-x-1.5 font-medium text-text">
              <Lock className="w-3.5 h-3.5 text-primary" />
              <span>SSO / SAML</span>
            </div>
            <p className="text-[11px] text-text-muted">Enterprise identity provider sync</p>
          </div>

          <div className="p-3 rounded border border-border bg-surface space-y-1">
            <div className="flex items-center space-x-1.5 font-medium text-text">
              <Clock className="w-3.5 h-3.5 text-primary" />
              <span>Audit Trails</span>
            </div>
            <p className="text-[11px] text-text-muted">Historical sign-in and action logs</p>
          </div>
        </div>
      </div>
    </div>
  );
};

